# Universal Warehouse Agent Workflow

## Overview

This document describes the architecture and workflow for transforming the comic-specific processing system into a **universal warehouse agent** capable of handling multiple product categories for an in-house online store.

## Table of Contents

1. [System Architecture](#system-architecture)
2. [Product Categories](#product-categories)
3. [Core Workflows](#core-workflows)
4. [User Interactions](#user-interactions)
5. [Implementation Steps](#implementation-steps)
6. [Technical Details](#technical-details)

---

## System Architecture

### High-Level Design

```
┌─────────────────────────────────────────────────────────────┐
│                  WAREHOUSE ORCHESTRATOR                      │
│  (Routes products to category-specific processors)          │
└──────────────────┬──────────────────────────────────────────┘
                   │
        ┌──────────┼──────────┬──────────┬──────────┐
        ▼          ▼          ▼          ▼          ▼
   ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐
   │ Comics │ │Apparel │ │  Toys  │ │ Books  │ │  Misc  │
   │Processor│ │Processor│ │Processor│ │Processor│ │Processor│
   └────┬───┘ └────┬───┘ └────┬───┘ └────┬───┘ └────┬───┘
        │          │          │          │          │
        └──────────┴──────────┴──────────┴──────────┘
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
    ┌──────────────────┐      ┌──────────────────┐
    │  WAREHOUSE TOOLS │      │  INTEGRATIONS    │
    │  =============== │      │  ============    │
    │  - Inventory     │      │  - Odoo.sh       │
    │  - Location      │      │  - Shopify       │
    │  - Pricing       │      │  - WooCommerce   │
    │  - Shipping      │      │  - eBay          │
    │  - Reporting     │      │  - Custom APIs   │
    └──────────────────┘      └──────────────────┘
```

### Component Responsibilities

#### **Warehouse Orchestrator**
- Receives incoming product images/data
- Detects product category (via vision or user input)
- Routes to appropriate category processor
- Manages shared state and database
- Coordinates multi-step workflows

#### **Category Processors**
Each processor handles category-specific logic:
- **Comics Processor**: Barcode → Comic Vine → Vision grading
- **Apparel Processor**: Label detection → Size/color extraction → Condition assessment
- **Toys Processor**: Barcode → Toy database → Packaging condition
- **Books Processor**: ISBN scan → BookFinder → Condition grading
- **Misc Processor**: Generic vision analysis → Manual fallback

#### **Warehouse Tools** (Shared Layer)
- Inventory management (add, update, query stock)
- Location tracking (bin assignment, warehouse mapping)
- Pricing engine (cost, markup, competitor analysis)
- Shipping calculator (dimensions, weight, carrier selection)
- Reporting (sales, inventory turns, dead stock)

#### **Integrations**
- **Odoo.sh**: Primary inventory system
- **E-commerce platforms**: Product listing sync
- **Shipping carriers**: Label generation, tracking
- **External APIs**: Price lookups, product databases

---

## Product Categories

### 1. Comics (Current Implementation)

**Processing Workflow:**
```
Image Input
    ↓
Barcode Scan (UPC/EAN)
    ↓
Comic Vine API Lookup
    ↓
Vision Analysis (defects)
    ↓
CGC Grading Engine
    ↓
Price Lookup (GoCollect/eBay)
    ↓
Odoo Upload
```

**Key Attributes:**
- Series, Issue Number, Publisher
- Grade (0.5 to 10.0)
- Defects (spine ticks, corner damage, etc.)
- Raw vs. Graded value
- CGC submission recommendation

---

### 2. Apparel (New Category)

**Processing Workflow:**
```
Image Input
    ↓
Detect Apparel Type (shirt, pants, etc.)
    ↓
Extract Brand (from label)
    ↓
Detect Size, Color, Material
    ↓
Condition Assessment (stains, holes, wear)
    ↓
Price Lookup (Poshmark, eBay)
    ↓
Odoo Upload
```

**Key Attributes:**
- Brand, Type (shirt, pants, jacket)
- Size, Color, Material
- Condition (New, Like New, Good, Fair)
- Defects (stains, holes, pilling)
- Retail vs. Resale price

**Example Vision Prompt:**
```
Analyze this apparel image:
1. Brand (check label/tag)
2. Type (t-shirt, jeans, dress, etc.)
3. Size (S/M/L/XL or numeric)
4. Primary color and pattern
5. Material (cotton, polyester, blend)
6. Condition defects (stains, holes, wear)
7. Estimated condition grade (New/Like New/Good/Fair/Poor)
```

---

### 3. Toys (New Category)

**Processing Workflow:**
```
Image Input
    ↓
Barcode Scan (if packaged)
    ↓
Toy Database Lookup (ToyBase, eBay)
    ↓
Vision Analysis (brand, type, condition)
    ↓
Packaging Assessment (NIB, opened, loose)
    ↓
Price Lookup (collector value)
    ↓
Odoo Upload
```

**Key Attributes:**
- Brand, Product Line, Character/Name
- Packaging condition (NIB, Box damage, Loose)
- Completeness (all parts/accessories)
- Year/Edition
- Collector value vs. Play value

**Example Vision Prompt:**
```
Analyze this toy image:
1. Brand (LEGO, Hasbro, Mattel, etc.)
2. Product type (action figure, building set, doll)
3. Character/theme if applicable
4. Packaging status (New in box, opened, no box)
5. Missing parts or accessories
6. Condition defects (scuffs, breaks, discoloration)
7. Estimated age/edition
```

---

### 4. Books (New Category)

**Processing Workflow:**
```
Image Input
    ↓
ISBN Barcode Scan
    ↓
BookFinder/Google Books API
    ↓
Edition Detection (1st edition, signed)
    ↓
Condition Assessment (dust jacket, pages)
    ↓
Price Lookup (AbeBooks, Amazon)
    ↓
Odoo Upload
```

**Key Attributes:**
- Title, Author, Publisher
- ISBN, Edition (1st, signed, etc.)
- Condition (Like New, Fine, Good, Acceptable)
- Dust jacket condition
- Collector value indicators

---

## Core Workflows

### Workflow 1: Daily Receiving Process

```
┌──────────────────────────────────────────────────────────┐
│ STEP 1: RECEIVING                                        │
└──────────────────────────────────────────────────────────┘
                           │
                           ▼
        ┌─────────────────────────────────┐
        │  Operator scans/photographs     │
        │  new inventory items            │
        └─────────────┬───────────────────┘
                      │
                      ▼
┌──────────────────────────────────────────────────────────┐
│ STEP 2: CATEGORY DETECTION                               │
└──────────────────────────────────────────────────────────┘
                           │
            ┌──────────────┼──────────────┐
            ▼              ▼              ▼
        [Comic]       [Apparel]        [Toy]
            │              │              │
            ▼              ▼              ▼
┌──────────────────────────────────────────────────────────┐
│ STEP 3: CATEGORY-SPECIFIC PROCESSING                     │
│  - Barcode scan (if applicable)                          │
│  - API lookups (Comic Vine, ISBN, UPC databases)         │
│  - Vision analysis (defects, condition)                  │
│  - Price lookup (eBay, specialized markets)              │
└──────────────┬───────────────────────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────────────────────┐
│ STEP 4: SHARED WAREHOUSE PROCESSING                      │
│  - Assign SKU                                            │
│  - Assign warehouse location (Bin A12, Shelf 3)          │
│  - Calculate pricing (cost + markup)                     │
│  - Upload to Odoo inventory                              │
└──────────────┬───────────────────────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────────────────────┐
│ STEP 5: E-COMMERCE SYNC                                  │
│  - Publish to Shopify/WooCommerce                        │
│  - Generate product description                          │
│  - Set pricing and shipping options                      │
└──────────────┬───────────────────────────────────────────┘
               │
               ▼
        [ Item Ready for Sale ]
```

---

### Workflow 2: Order Fulfillment

```
┌──────────────────────────────────────────────────────────┐
│ INCOMING ORDER                                           │
│  Customer purchases "Amazing Spider-Man #300"            │
└──────────────┬───────────────────────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────────────────────┐
│ WAREHOUSE QUERY                                          │
│  - Find item in Odoo by SKU                              │
│  - Get warehouse location: "Comic Bin C-14"              │
│  - Reserve inventory (mark as pending)                   │
└──────────────┬───────────────────────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────────────────────┐
│ PICK & PACK                                              │
│  - Generate pick list for operator                       │
│  - Operator retrieves from Bin C-14                      │
│  - Scan to confirm correct item                          │
│  - Pack with appropriate protection                      │
└──────────────┬───────────────────────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────────────────────┐
│ SHIPPING                                                 │
│  - Calculate shipping (weight, dimensions, carrier)      │
│  - Generate shipping label                               │
│  - Update Odoo (mark as shipped)                         │
│  - Sync tracking to e-commerce platform                  │
└──────────────┬───────────────────────────────────────────┘
               │
               ▼
        [ Order Complete ]
```

---

### Workflow 3: Inventory Management

```
┌──────────────────────────────────────────────────────────┐
│ DAILY OPERATIONS                                         │
└──────────────────────────────────────────────────────────┘
           │
           ├─────► Query Stock Levels
           │         - "How many comics in stock?"
           │         - "Low stock alert: Toys category"
           │
           ├─────► Location Lookup
           │         - "Where is SKU ABC-123?"
           │         - "What's in Bin A-15?"
           │
           ├─────► Price Updates
           │         - Daily eBay price sync
           │         - Markdown old inventory
           │
           ├─────► Dead Stock Report
           │         - Items not sold in 90 days
           │         - Suggest price reductions
           │
           └─────► Performance Metrics
                     - Sales by category
                     - Inventory turnover rate
                     - Top selling items
```

---

## User Interactions

### CLI Interface

```bash
# Receive new inventory
$ python warehouse_agent.py receive --image sample_comics/spiderman.jpg
🔍 Analyzing image...
📦 Category detected: Comic Book
✅ Barcode found: 75960608936800111
✅ Comic Vine: Amazing Spider-Man #1 (2018)
📊 Grade: 9.2 (Near Mint-)
💰 Price: $15.00 (raw) / $85.00 (graded)
📍 Assigned location: Comic Bin C-14
✅ Uploaded to Odoo (SKU: MARV-AMAZSPID-0001-92)

# Query inventory
$ python warehouse_agent.py query --category comics --status in_stock
Found 1,247 comics in stock:
  - Amazing Spider-Man: 43 issues
  - X-Men: 67 issues
  - Batman: 38 issues
  ...

# Fulfill order
$ python warehouse_agent.py fulfill --order-id 12345
Order #12345: Amazing Spider-Man #300
📍 Location: Comic Bin C-14
📦 Packing instructions: Use comic mailer + cardboard backing
🚚 Shipping: USPS First Class (3 oz)
✅ Label generated: tracking-12345.pdf

# Process batch
$ python warehouse_agent.py batch --directory incoming_inventory/
Processing 150 items...
  [====================] 100% Complete

Results:
  ✅ 142 processed successfully
  ⚠️  6 require manual review
  ❌ 2 failed (corrupted images)

# Generate reports
$ python warehouse_agent.py report --type daily-sales
Daily Sales Report (2024-01-06):
  Comics: $1,247.50 (23 items)
  Apparel: $892.00 (15 items)
  Toys: $456.75 (8 items)
  Total: $2,596.25 (46 items)
```

---

### Web Dashboard (Future)

```
┌─────────────────────────────────────────────────────────┐
│ WAREHOUSE DASHBOARD                          [Admin ▼]  │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  📊 Today's Metrics                                     │
│  ┌──────────┬──────────┬──────────┬──────────┐        │
│  │ Received │ Shipped  │ Revenue  │ Pending  │        │
│  │   47     │    23    │ $1,247   │    12    │        │
│  └──────────┴──────────┴──────────┴──────────┘        │
│                                                         │
│  📦 Recent Activity                                     │
│  ┌─────────────────────────────────────────────┐      │
│  │ 2:45 PM  Received: Apparel (Nike shirt)     │      │
│  │ 2:32 PM  Shipped: Comic (X-Men #1)          │      │
│  │ 2:15 PM  Received: Toy (LEGO Star Wars)     │      │
│  └─────────────────────────────────────────────┘      │
│                                                         │
│  🔍 Quick Actions                                       │
│  [Receive Item] [Fulfill Order] [Search Inventory]     │
│                                                         │
│  📈 Inventory by Category                               │
│  Comics:  ████████░░ 1,247 items                       │
│  Apparel: ██████░░░░   687 items                       │
│  Toys:    ███░░░░░░░   342 items                       │
│  Books:   ██░░░░░░░░   198 items                       │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

### API Endpoints (Future)

```python
# Receive inventory programmatically
POST /api/v1/inventory/receive
{
  "image_url": "https://storage.com/item.jpg",
  "category": "comics",  # optional, auto-detected if not provided
  "source": "estate_sale_batch_1"
}

Response:
{
  "success": true,
  "sku": "MARV-AMAZSPID-0001-92",
  "location": "Comic Bin C-14",
  "odoo_id": 12345,
  "metadata": {
    "series": "Amazing Spider-Man",
    "issue": "1",
    "grade": 9.2,
    "price": 15.00
  }
}

# Query inventory
GET /api/v1/inventory?category=comics&min_grade=9.0

# Fulfill order
POST /api/v1/orders/fulfill
{
  "order_id": "12345",
  "carrier": "usps",
  "service": "first_class"
}
```

---

## Implementation Steps

### Phase 1: Refactor Current Comic System (Week 1)

**Goal**: Convert comic-specific code into category processor

1. **Create base processor class**
   ```python
   class BaseProductProcessor:
       def analyze(self, image_path):
           """Override in subclass"""
           pass

       def grade(self, metadata):
           """Override in subclass"""
           pass

       def price(self, metadata):
           """Override in subclass"""
           pass
   ```

2. **Move comic code into ComicsProcessor**
   - Inherit from BaseProductProcessor
   - Keep existing barcode → Comic Vine → vision workflow
   - Keep CGC grading engine

3. **Extract shared warehouse tools**
   - Move Odoo integration to shared layer
   - Create inventory management tools
   - Create location assignment tools
   - Create pricing tools

4. **Test comic processing still works**

---

### Phase 2: Build Orchestrator (Week 2)

**Goal**: Route products to correct processor

1. **Create orchestrator class**
   ```python
   class WarehouseOrchestrator:
       def __init__(self):
           self.processors = {
               'comics': ComicsProcessor(),
               'apparel': ApparelProcessor(),  # placeholder
               'toys': ToysProcessor(),        # placeholder
               'books': BooksProcessor(),      # placeholder
           }

       def detect_category(self, image_path):
           """Use vision to detect product category"""
           pass

       def process_item(self, image_path, category=None):
           if not category:
               category = self.detect_category(image_path)

           processor = self.processors.get(category)
           return processor.analyze(image_path)
   ```

2. **Implement category detection**
   - Vision prompt: "What type of product is this? (comic, apparel, toy, book, other)"
   - Return category with confidence score

3. **Add routing logic**
   - Route to appropriate processor
   - Handle unknown categories gracefully

4. **Test with comic images** (should route to ComicsProcessor)

---

### Phase 3: Add First New Category - Apparel (Week 3)

**Goal**: Prove multi-category architecture works

1. **Create ApparelProcessor**
   ```python
   class ApparelProcessor(BaseProductProcessor):
       def analyze(self, image_path):
           # Vision analysis for brand, size, color, material
           metadata = self._vision_analyze(image_path)

           # Condition assessment
           condition = self._assess_condition(metadata)

           # Price lookup
           price = self._lookup_price(metadata)

           return {
               'category': 'apparel',
               'brand': metadata['brand'],
               'type': metadata['type'],
               'size': metadata['size'],
               'color': metadata['color'],
               'condition': condition,
               'price': price
           }
   ```

2. **Create apparel-specific vision prompts**

3. **Add apparel condition grading**
   - New/Like New/Good/Fair/Poor scale
   - Defect detection (stains, holes, wear)

4. **Add price lookup** (Poshmark API or web scraping)

5. **Test with sample apparel images**

---

### Phase 4: Add Remaining Categories (Weeks 4-5)

**Goal**: Complete multi-category support

1. **Implement ToysProcessor**
   - Barcode scanning for packaged toys
   - Vision analysis for loose toys
   - Packaging condition assessment
   - Price lookup (eBay, collector databases)

2. **Implement BooksProcessor**
   - ISBN barcode scanning
   - Google Books / BookFinder API
   - Edition detection (1st edition, signed)
   - Condition grading
   - Price lookup (AbeBooks, Amazon)

3. **Test each category independently**

4. **Test multi-category batch processing**

---

### Phase 5: Enhanced Warehouse Tools (Week 6)

**Goal**: Add location tracking and fulfillment

1. **Location management**
   ```python
   class LocationManager:
       def assign_location(self, sku, category):
           """Smart bin assignment by category"""
           # Comics → C bins, Apparel → A bins, etc.
           pass

       def find_item(self, sku):
           """Return warehouse location"""
           pass

       def get_bin_contents(self, bin_id):
           """List all items in a bin"""
           pass
   ```

2. **Fulfillment workflow**
   ```python
   class FulfillmentEngine:
       def create_pick_list(self, order_id):
           """Generate pick list for warehouse operator"""
           pass

       def generate_shipping_label(self, order_id, carrier):
           """Create shipping label"""
           pass

       def mark_shipped(self, order_id, tracking):
           """Update inventory and sync to e-commerce"""
           pass
   ```

3. **Inventory queries**
   - Stock levels by category
   - Low stock alerts
   - Dead stock reports (items not sold in X days)

---

### Phase 6: E-Commerce Integration (Week 7)

**Goal**: Auto-publish to online store

1. **Shopify connector**
   ```python
   class ShopifyConnector:
       def create_product(self, metadata):
           """Create product listing"""
           pass

       def update_inventory(self, sku, quantity):
           """Sync stock levels"""
           pass

       def get_orders(self, status='unfulfilled'):
           """Pull orders for fulfillment"""
           pass
   ```

2. **WooCommerce connector** (similar structure)

3. **Auto-sync workflow**
   - When item added to Odoo → Auto-publish to Shopify
   - When order placed → Auto-create fulfillment task
   - When shipped → Auto-update tracking

---

### Phase 7: CLI & Reporting (Week 8)

**Goal**: Operational interface for warehouse staff

1. **CLI commands**
   - `receive` - Process new inventory
   - `query` - Search inventory
   - `fulfill` - Fulfill orders
   - `batch` - Process multiple items
   - `report` - Generate reports

2. **Reports**
   - Daily sales by category
   - Inventory turnover rate
   - Best/worst performing items
   - Revenue forecasting

3. **Alerts**
   - Low stock notifications
   - Price drop opportunities
   - Pending fulfillments

---

## Technical Details

### Database Schema

```sql
-- Products table (enhanced for multi-category)
CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    sku VARCHAR(50) UNIQUE,
    category VARCHAR(20),  -- 'comics', 'apparel', 'toys', 'books'

    -- Common fields
    name TEXT,
    description TEXT,
    cost DECIMAL(10,2),
    price DECIMAL(10,2),
    condition VARCHAR(20),

    -- Category-specific JSON
    metadata JSON,  -- Store category-specific attributes

    -- Warehouse
    location VARCHAR(50),  -- "Bin C-14"
    quantity INTEGER DEFAULT 1,

    -- Tracking
    received_at TIMESTAMP,
    sold_at TIMESTAMP,
    odoo_id INTEGER,
    shopify_id INTEGER,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Example metadata for comics:
{
  "series": "Amazing Spider-Man",
  "issue_number": "1",
  "publisher": "Marvel",
  "grade": 9.2,
  "defects": ["minor_spine_tick"],
  "cgc_recommendation": "YES"
}

-- Example metadata for apparel:
{
  "brand": "Nike",
  "type": "t-shirt",
  "size": "L",
  "color": "blue",
  "material": "cotton",
  "defects": ["minor_pilling"]
}
```

### Configuration

```python
# config.py
CATEGORY_PROCESSORS = {
    'comics': {
        'enabled': True,
        'use_barcode': True,
        'use_vision': True,
        'apis': ['comicvine', 'gocollect'],
    },
    'apparel': {
        'enabled': True,
        'use_barcode': False,
        'use_vision': True,
        'apis': ['poshmark'],
    },
    'toys': {
        'enabled': True,
        'use_barcode': True,
        'use_vision': True,
        'apis': ['toybase', 'ebay'],
    },
    'books': {
        'enabled': True,
        'use_barcode': True,
        'use_vision': False,
        'apis': ['google_books', 'abebooks'],
    }
}

WAREHOUSE_CONFIG = {
    'location_prefix': {
        'comics': 'C',
        'apparel': 'A',
        'toys': 'T',
        'books': 'B',
    },
    'default_markup': 2.5,  # 150% markup
    'auto_publish': True,
    'e_commerce_platform': 'shopify',
}
```

---

## Summary

This warehouse agent architecture provides:

1. **Scalability**: Easy to add new product categories
2. **Modularity**: Category processors are independent
3. **Reusability**: Shared tools across all categories
4. **Automation**: Minimal manual intervention
5. **Integration**: Works with existing Odoo + future e-commerce platforms

### Current State → Future State

| Feature | Current (Comics Only) | Future (Universal) |
|---------|----------------------|-------------------|
| Categories | Comics only | Comics, Apparel, Toys, Books, Custom |
| Processing | Barcode → API → Vision | Category-specific workflows |
| Inventory | Odoo upload | Odoo + Location tracking |
| E-Commerce | Manual | Auto-sync to Shopify/WooCommerce |
| Fulfillment | Manual | Automated pick/pack/ship |
| Reporting | None | Daily sales, inventory, metrics |
| Interface | Python scripts | CLI + API + Web dashboard |

### Next Immediate Steps

1. ✅ **Complete current comic upload** (in progress, 976+ items)
2. **Fix publisher bug** and re-upload failed comics
3. **Test barcode enhancement** on sample batch
4. **Begin Phase 1**: Refactor comic code into processor pattern
5. **Begin Phase 2**: Build orchestrator for category routing

---

**Questions or need clarification on any section?** This document serves as the blueprint for transforming the comic-specific system into a full warehouse management agent.
