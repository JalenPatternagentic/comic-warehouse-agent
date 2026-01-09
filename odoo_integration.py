#!/usr/bin/env python3
"""
Odoo Integration Module
Automatically creates products in Odoo Inventory with real-time sync
"""
import os
import logging
import xmlrpc.client
import base64
from dotenv import load_dotenv

load_dotenv()

class OdooConnector:
    def __init__(self):
        self.url = os.getenv('ODOO_URL')
        self.db = os.getenv('ODOO_DB')
        self.username = os.getenv('ODOO_USERNAME')
        self.api_key = os.getenv('ODOO_API_KEY')

        self.uid = None
        self.models = None
        self.category_cache = {}

        if not all([self.url, self.db, self.username, self.api_key]):
            logging.warning("Odoo credentials not fully configured. Skipping Odoo sync.")
            self.enabled = False
        else:
            self.enabled = True
            self._connect()

    def _connect(self):
        """Establish connection to Odoo"""
        try:
            # Common endpoint for authentication
            common = xmlrpc.client.ServerProxy(f'{self.url}/xmlrpc/2/common')

            # Authenticate
            self.uid = common.authenticate(self.db, self.username, self.api_key, {})

            if not self.uid:
                logging.error("❌ Odoo authentication failed. Check credentials.")
                self.enabled = False
                return

            # Models endpoint for CRUD operations
            self.models = xmlrpc.client.ServerProxy(f'{self.url}/xmlrpc/2/object')

            logging.info(f"✅ Connected to Odoo at {self.url}")
            logging.info(f"   Database: {self.db}")
            logging.info(f"   User ID: {self.uid}")

        except Exception as e:
            logging.error(f"❌ Failed to connect to Odoo: {e}")
            self.enabled = False

    def _execute_kw(self, model, method, args, kwargs=None):
        """Execute Odoo API call"""
        if kwargs is None:
            kwargs = {}
        return self.models.execute_kw(
            self.db, self.uid, self.api_key,
            model, method, args, kwargs
        )

    def get_or_create_category(self, publisher):
        """Get or create product category for publisher"""
        if not self.enabled:
            return None

        # Check cache
        if publisher in self.category_cache:
            return self.category_cache[publisher]

        try:
            # First, ensure "Comics" parent category exists
            comics_category = self._execute_kw(
                'product.category', 'search',
                [[('name', '=', 'Comics')]]
            )

            if not comics_category:
                # Create Comics parent category
                comics_category_id = self._execute_kw(
                    'product.category', 'create',
                    [{'name': 'Comics'}]
                )
                logging.info(f"✅ Created 'Comics' category (ID: {comics_category_id})")
            else:
                comics_category_id = comics_category[0]

            # Now create/get publisher subcategory
            publisher_name = publisher if publisher else 'Unknown'
            category_ids = self._execute_kw(
                'product.category', 'search',
                [[('name', '=', publisher_name), ('parent_id', '=', comics_category_id)]]
            )

            if category_ids:
                category_id = category_ids[0]
            else:
                # Create publisher category under Comics
                category_id = self._execute_kw(
                    'product.category', 'create',
                    [{
                        'name': publisher_name,
                        'parent_id': comics_category_id
                    }]
                )
                logging.info(f"✅ Created category: Comics / {publisher_name} (ID: {category_id})")

            # Cache it
            self.category_cache[publisher] = category_id
            return category_id

        except Exception as e:
            logging.error(f"Failed to create category for {publisher}: {e}")
            return None

    def create_product(self, comic_data, image_path=None):
        """
        Create product in Odoo Inventory

        Args:
            comic_data: Dict with series, issue, grade, values, etc.
            image_path: Optional path to comic book image file
        """
        if not self.enabled:
            return None

        try:
            # Get or create category
            category_id = self.get_or_create_category(comic_data.get('publisher'))

            # Generate SKU
            publisher = comic_data.get('publisher') or 'Unknown'
            series = comic_data.get('series') or 'Unknown'
            issue_number = comic_data.get('issue_number') or 'None'
            grade = comic_data.get('grade', 0)

            publisher_code = publisher[:4].upper()
            series_code = ''.join(c for c in series if c.isalnum())[:10].upper()
            issue_code = str(issue_number).zfill(4)
            grade_code = str(int(float(grade) * 10)).zfill(2)
            sku = f"{publisher_code}-{series_code}-{issue_code}-{grade_code}"

            # Product name
            product_name = f"{comic_data.get('series')} #{comic_data.get('issue_number')} ({comic_data.get('grade_label')})"

            # Check if product already exists
            existing = self._execute_kw(
                'product.template', 'search',
                [[('default_code', '=', sku)]]
            )

            if existing:
                logging.info(f"⏭️  Product already exists in Odoo: {sku}")
                return existing[0]

            # Description
            description = f"""Comic Book - Graded and Ready for CGC Submission

Series: {comic_data.get('series')}
Issue: #{comic_data.get('issue_number')}
Publisher: {comic_data.get('publisher', 'Unknown')}

CGC GRADING ANALYSIS:
- Estimated Grade: {comic_data.get('grade')} ({comic_data.get('grade_label')})
- Current Raw Value: ${comic_data.get('raw_value', 0):.2f}
- Estimated Graded Value: ${comic_data.get('graded_value', 0):.2f}

CGC SUBMISSION RECOMMENDATION:
- Recommendation: {comic_data.get('cgc_recommendation', 'UNKNOWN').upper()}
- Expected ROI: ${comic_data.get('expected_roi', 0):.2f}
- Grading Cost: ${comic_data.get('grading_cost', 0):.2f}
"""

            # Encode image if provided
            image_base64 = None
            if image_path and os.path.exists(image_path):
                try:
                    with open(image_path, 'rb') as img_file:
                        image_base64 = base64.b64encode(img_file.read()).decode('utf-8')
                    logging.debug(f"Encoded image: {len(image_base64)} bytes")
                except Exception as img_error:
                    logging.warning(f"Failed to encode image {image_path}: {img_error}")

            # Create product
            product_vals = {
                'name': product_name,
                'default_code': sku,
                'categ_id': category_id,
                'list_price': float(comic_data.get('raw_value', 0)),
                'standard_price': 0.0,  # Cost (set if you track acquisition cost)
                'type': 'consu',  # Consumable product (compatible with all Odoo versions)
                'description': description,
                'sale_ok': True,
                'purchase_ok': False,
            }

            # Add image if available
            if image_base64:
                product_vals['image_1920'] = image_base64

            product_id = self._execute_kw(
                'product.template', 'create',
                [product_vals]
            )

            logging.info(f"✅ Created in Odoo: {product_name} (ID: {product_id}, SKU: {sku})")
            return product_id

        except Exception as e:
            logging.error(f"Failed to create product in Odoo: {e}")
            logging.error(f"Comic data: {comic_data.get('series')} #{comic_data.get('issue_number')}")
            return None

    def test_connection(self):
        """Test Odoo connection and permissions"""
        if not self.enabled:
            print("❌ Odoo not configured")
            return False

        try:
            # Try to read product categories (low-risk read operation)
            categories = self._execute_kw(
                'product.category', 'search_read',
                [[]], {'fields': ['name'], 'limit': 5}
            )

            print(f"✅ Odoo connection successful!")
            print(f"   Found {len(categories)} product categories")
            for cat in categories:
                print(f"   - {cat['name']}")

            return True

        except Exception as e:
            print(f"❌ Connection test failed: {e}")
            return False

# Global instance
_odoo_connector = None

def get_odoo_connector():
    """Get or create Odoo connector instance"""
    global _odoo_connector
    if _odoo_connector is None:
        _odoo_connector = OdooConnector()
    return _odoo_connector

if __name__ == "__main__":
    # Test the connection
    print("Testing Odoo connection...\n")
    connector = get_odoo_connector()
    connector.test_connection()
