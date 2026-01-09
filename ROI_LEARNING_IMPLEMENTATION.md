# ROI & Learning System - Implementation Guide

**ADD THIS SECTION TO Comic_Agent_Development_notes.md**

---

## ROI & Learning System

### Overview
Intelligent CGC submission decision-making based on comic value and expected ROI, with continuous learning from actual CGC grades.

### Core Workflow

```
Image Scan → Value Check → High Value? → Grade Estimate → ROI Calculation → 
User Decision → CGC Submission → Actual Grade Return → Learning Loop
```

---

## 1. High-Value Comic Detection

### Implementation
```python
def is_high_value_comic(
    series_title: str,
    issue_number: str,
    pricing_data: dict
) -> dict:
    """
    Determines if comic is worth CGC grading consideration
    
    Criteria:
    - Estimated value > $100 (configurable threshold)
    - Key issue (first appearance, death, etc.)
    - Trending comic
    - High demand series
    
    Returns:
        {
            'is_high_value': bool,
            'estimated_value': float,
            'value_reason': str,
            'market_demand': str,
            'pricing_sources': list
        }
    """
    # Get value from GoCollect
    gocollect_value = pricing_data.get('gocollect_fmv', 0)
    
    # Get value from eBay sold listings
    ebay_avg = calculate_ebay_average(pricing_data.get('ebay_listings', []))
    
    # Consensus value (weighted average)
    estimated_value = (gocollect_value * 0.6) + (ebay_avg * 0.4)
    
    # Check key issue database
    key_issue_data = KEY_ISSUES.get(series_title, {}).get(issue_number)
    
    # Determine if high value
    is_high_value = estimated_value >= 100
    
    # Build reason
    if key_issue_data:
        value_reason = key_issue_data['reason']
        market_demand = 'high'
    elif estimated_value >= 500:
        value_reason = 'High market value comic'
        market_demand = 'high'
    elif estimated_value >= 200:
        value_reason = 'Moderate value comic'
        market_demand = 'medium'
    else:
        value_reason = 'Standard value comic'
        market_demand = 'low'
    
    return {
        'is_high_value': is_high_value,
        'estimated_value': estimated_value,
        'value_reason': value_reason,
        'market_demand': market_demand,
        'pricing_sources': {
            'gocollect': gocollect_value,
            'ebay': ebay_avg
        }
    }


# Key Issue Database (expandable)
KEY_ISSUES = {
    'Amazing Spider-Man': {
        '1': {'reason': 'First appearance of Spider-Man', 'min_value': 50000},
        '129': {'reason': 'First appearance of Punisher', 'min_value': 5000},
        '300': {'reason': 'First full appearance of Venom', 'min_value': 400},
    },
    'Batman': {
        '1': {'reason': 'First appearance of Batman and Joker', 'min_value': 500000},
        '251': {'reason': 'First Joker story', 'min_value': 1000},
    },
    'X-Men': {
        '1': {'reason': 'First appearance of X-Men', 'min_value': 40000},
        '94': {'reason': 'New X-Men begin', 'min_value': 2000},
        '101': {'reason': 'First appearance Phoenix', 'min_value': 800},
    }
    # Expand with more key issues over time
}
```

---

## 2. ROI Calculation

### CGC Cost Structure
```python
CGC_COSTS = {
    'grading_tiers': {
        'walkthrough': 150,      # Same day, $10k+ value
        'express': 65,           # 5-10 days, up to $10k
        'standard': 30,          # 25-35 days, up to $1k
        'economy': 22,           # 40-50 days, up to $400
    },
    'shipping': {
        'to_cgc': 20,           # Insured shipping to CGC
        'from_cgc': 20,         # Return shipping
    },
    'insurance_rate': 0.01,     # 1% of declared value
}
```

### Implementation
```python
def calculate_cgc_roi(
    estimated_grade: float,
    estimated_value: float,
    defect_count: int
) -> dict:
    """
    Calculate expected ROI for CGC grading
    
    Decision Logic:
    - Must net at least $50 profit after all costs
    - Factor in grading confidence
    - Consider opportunity cost
    
    Returns:
        {
            'send_to_cgc': bool,
            'expected_roi': float,
            'grading_cost': float,
            'estimated_graded_value': float,
            'confidence': float,
            'recommendation': str,
            'cost_breakdown': dict
        }
    """
    # Select appropriate grading tier
    if estimated_value >= 10000:
        grading_fee = 150
        tier = 'walkthrough'
    elif estimated_value >= 1000:
        grading_fee = 65
        tier = 'express'
    elif estimated_value >= 400:
        grading_fee = 30
        tier = 'standard'
    else:
        grading_fee = 22
        tier = 'economy'
    
    # Calculate total costs
    shipping = 40  # Round trip
    insurance = estimated_value * 0.01
    total_cost = grading_fee + shipping + insurance
    
    # Estimate value after grading (CGC premium)
    # High grades get bigger premiums
    grade_premium = {
        10.0: 1.50,  # 50% premium
        9.9: 1.45,
        9.8: 1.40,
        9.6: 1.35,
        9.4: 1.30,
        9.2: 1.25,
        9.0: 1.20,
        8.5: 1.15,
        8.0: 1.10,
        7.5: 1.05,
        7.0: 1.02,
        # Below 7.0 may not add value
    }
    
    multiplier = grade_premium.get(estimated_grade, 1.0)
    estimated_graded_value = estimated_value * multiplier
    
    # Calculate ROI
    expected_roi = estimated_graded_value - estimated_value - total_cost
    
    # Confidence based on defect count and grade
    if defect_count == 0 and estimated_grade >= 9.6:
        confidence = 0.90
    elif defect_count <= 2 and estimated_grade >= 9.0:
        confidence = 0.80
    elif defect_count <= 4:
        confidence = 0.70
    else:
        confidence = 0.60
    
    # Decision: Must net at least $50
    send_to_cgc = expected_roi >= 50
    
    # Build recommendation
    if send_to_cgc:
        recommendation = f"✅ SEND TO CGC - Expected profit: ${expected_roi:.2f}"
    elif expected_roi >= 20:
        recommendation = f"⚠️ MARGINAL - Small profit: ${expected_roi:.2f}"
    else:
        recommendation = f"❌ DO NOT SEND - Loss/minimal gain: ${expected_roi:.2f}"
    
    return {
        'send_to_cgc': send_to_cgc,
        'expected_roi': expected_roi,
        'grading_cost': total_cost,
        'estimated_raw_value': estimated_value,
        'estimated_graded_value': estimated_graded_value,
        'confidence': confidence,
        'recommendation': recommendation,
        'cost_breakdown': {
            'grading_tier': tier,
            'grading_fee': grading_fee,
            'shipping': shipping,
            'insurance': insurance,
            'total': total_cost
        }
    }
```

---

## 3. Database Schema

### High-Value Comics Table
```python
class HighValueComic(Base):
    __tablename__ = 'high_value_comics'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    issue_id = Column(Integer, ForeignKey('issue.id'), nullable=False)
    
    # Value metrics
    estimated_raw_value = Column(Numeric(10, 2))
    estimated_graded_value = Column(Numeric(10, 2))
    value_reason = Column(Text)
    market_demand = Column(String)  # 'high', 'medium', 'low'
    
    # Pricing sources
    gocollect_value = Column(Numeric(10, 2))
    ebay_avg_value = Column(Numeric(10, 2))
    
    # CGC decision
    estimated_grade = Column(Numeric(3, 1))
    grade_label = Column(String)
    grade_confidence = Column(Numeric(3, 2))
    expected_roi = Column(Numeric(10, 2))
    grading_cost = Column(Numeric(10, 2))
    
    cgc_recommendation = Column(String)  # 'send', 'hold', 'marginal'
    recommendation_reason = Column(Text)
    
    # User decision tracking
    user_decision = Column(String)  # 'sent', 'held', 'sold_raw', 'pending'
    decision_date = Column(DateTime)
    
    # CGC submission tracking
    cgc_submission_date = Column(DateTime)
    cgc_cert_number = Column(String, unique=True)
    cgc_actual_grade = Column(Numeric(3, 1))
    cgc_return_date = Column(DateTime)
    
    # Learning metrics
    grade_variance = Column(Numeric(3, 2))  # actual - estimated
    roi_actual = Column(Numeric(10, 2))
    sale_price = Column(Numeric(10, 2))
    sale_date = Column(DateTime)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())
    
    # Relationships
    issue = relationship("Issue", back_populates="high_value_record")
```

---

## 4. Learning Loop

### Process CGC Returns
```python
def process_cgc_return(cgc_cert_number: str, actual_grade: float):
    """
    Process returned CGC grade and learn from variance
    
    This is the core learning mechanism that improves future estimates
    """
    db = next(get_db())
    
    # Find comic by cert number
    comic = db.query(HighValueComic).filter_by(
        cgc_cert_number=cgc_cert_number
    ).first()
    
    if not comic:
        logging.error(f"No comic found with cert: {cgc_cert_number}")
        return None
    
    # Record actual grade
    comic.cgc_actual_grade = actual_grade
    comic.cgc_return_date = datetime.now()
    
    # Calculate variance
    variance = actual_grade - comic.estimated_grade
    comic.grade_variance = variance
    
    # Log results
    logging.info("="* 60)
    logging.info("📊 CGC RETURN - LEARNING DATA")
    logging.info("="*60)
    logging.info(f"Comic: {comic.issue.series.title} #{comic.issue.issue_number}")
    logging.info(f"Estimated Grade: {comic.estimated_grade} ({comic.grade_label})")
    logging.info(f"Actual Grade: {actual_grade}")
    logging.info(f"Variance: {variance:+.1f}")
    
    # Analyze accuracy
    if abs(variance) <= 0.2:
        accuracy = "EXCELLENT"
        logging.info("✅ Grade estimate was highly accurate!")
    elif abs(variance) <= 0.5:
        accuracy = "GOOD"
        logging.info("✅ Grade estimate within acceptable range")
    elif abs(variance) <= 1.0:
        accuracy = "FAIR"
        logging.warning("⚠️ Notable variance, review defect assessment")
    else:
        accuracy = "POOR"
        logging.error("❌ Large variance detected - calibration needed!")
    
    # Trigger learning if needed
    if abs(variance) > 0.5:
        analyze_and_learn(comic, variance)
    
    db.commit()
    
    return {
        'cert_number': cgc_cert_number,
        'estimated_grade': comic.estimated_grade,
        'actual_grade': actual_grade,
        'variance': variance,
        'accuracy': accuracy
    }
```

### Learning Analysis
```python
def analyze_and_learn(comic: HighValueComic, variance: float):
    """
    Analyze variance patterns and adjust grading parameters
    
    Learning Strategies:
    1. Track defect-specific patterns
    2. Adjust defect penalties
    3. Series-specific learning
    4. Era-specific adjustments
    """
    db = next(get_db())
    
    # Get all historical data for pattern analysis
    all_returns = db.query(HighValueComic).filter(
        HighValueComic.cgc_actual_grade.isnot(None)
    ).all()
    
    if len(all_returns) < 10:
        logging.info("⏳ Need more data (10+ returns) for pattern analysis")
        return
    
    # Calculate aggregate metrics
    variances = [c.grade_variance for c in all_returns if c.grade_variance]
    avg_variance = sum(variances) / len(variances)
    
    logging.info("\n📈 LEARNING ANALYSIS:")
    logging.info(f"Total CGC Returns: {len(all_returns)}")
    logging.info(f"Average Variance: {avg_variance:+.2f}")
    
    # Check if consistently over/under-estimating
    if avg_variance > 0.3:
        logging.warning("📉 System OVER-estimates grades on average")
        logging.info("💡 Suggestion: Increase defect penalties by 10%")
    elif avg_variance < -0.3:
        logging.warning("📈 System UNDER-estimates grades on average")
        logging.info("💡 Suggestion: Decrease defect penalties by 10%")
    
    # Series-specific learning
    series_returns = [c for c in all_returns 
                     if c.issue.series.title == comic.issue.series.title]
    
    if len(series_returns) >= 5:
        series_avg = sum(c.grade_variance for c in series_returns) / len(series_returns)
        logging.info(f"\n📊 Series '{comic.issue.series.title}' Analysis:")
        logging.info(f"   Returns: {len(series_returns)}")
        logging.info(f"   Avg Variance: {series_avg:+.2f}")
        
        if abs(series_avg) > 0.5:
            logging.info("   💡 This series needs calibration")
    
    # TODO: Implement automatic defect penalty adjustments
    # TODO: Create series-specific grading profiles
```

### Learning Metrics Dashboard
```python
def print_learning_metrics():
    """Display learning system performance"""
    db = next(get_db())
    
    returns = db.query(HighValueComic).filter(
        HighValueComic.cgc_actual_grade.isnot(None)
    ).all()
    
    if not returns:
        print("No CGC returns yet - no learning data available")
        return
    
    # Calculate metrics
    variances = [c.grade_variance for c in returns]
    within_half = sum(1 for v in variances if abs(v) <= 0.5)
    within_one = sum(1 for v in variances if abs(v) <= 1.0)
    
    accuracy_rate = (within_half / len(returns)) * 100
    
    print("\n" + "="*60)
    print("🎯 LEARNING SYSTEM METRICS")
    print("="*60)
    print(f"Total CGC Returns: {len(returns)}")
    print(f"Within ±0.5 grades: {within_half} ({accuracy_rate:.1f}%)")
    print(f"Within ±1.0 grades: {within_one} ({within_one/len(returns)*100:.1f}%)")
    print(f"Average Variance: {sum(variances)/len(variances):+.2f}")
    print()
    
    # ROI performance
    profitable = sum(1 for c in returns if c.roi_actual and c.roi_actual > 50)
    if profitable:
        print(f"Profitable Submissions: {profitable}/{len(returns)} "
              f"({profitable/len(returns)*100:.1f}%)")
    
    print("="*60 + "\n")
```

---

## 5. Integration into run_workflow.py

```python
def process_single_comic(db: Session, image_file: dict):
    """Enhanced workflow with ROI and learning"""
    
    logging.info(f"--- Processing {image_file['name']} ---")
    
    try:
        # 1. Vision analysis (existing)
        vision_data = process_comic_image_mock(image_file['name'])
        logging.info(f"Vision Result: {vision_data['series_title']} "
                    f"#{vision_data['issue_number']}, "
                    f"Defects: {vision_data['defects']}")
        
        # 2. Get issue from Comic Vine (existing)
        issue = get_or_create_issue_from_comicvine(
            db, vision_data['series_title'], vision_data['issue_number']
        )
        
        if not issue:
            logging.warning(f"Failed to identify comic. Skipping.")
            return
        
        # 3. Apply CGC grading (existing)
        grade = apply_grading_rules(vision_data['defects'])
        grade_label = get_grade_label(grade)
        logging.info(f"CGC Grade: {grade} ({grade_label})")
        
        # 4. Get pricing data (existing)
        pricing_data = {
            'gocollect_fmv': None,  # Would come from update_pricing_for_issue
            'ebay_listings': []
        }
        update_pricing_for_issue(db, issue, grade)
        
        # 5. NEW: Check if high value
        value_check = is_high_value_comic(
            series_title=vision_data['series_title'],
            issue_number=vision_data['issue_number'],
            pricing_data=pricing_data
        )
        
        if value_check['is_high_value']:
            logging.info(f"💰 HIGH VALUE COMIC DETECTED")
            logging.info(f"   Value: ${value_check['estimated_value']:.2f}")
            logging.info(f"   Reason: {value_check['value_reason']}")
            
            # 6. NEW: Calculate ROI
            defect_count = len(vision_data['defects'].split(',')) if vision_data['defects'] != 'no_defects' else 0
            
            roi_data = calculate_cgc_roi(
                estimated_grade=grade,
                estimated_value=value_check['estimated_value'],
                defect_count=defect_count
            )
            
            logging.info(f"\n{roi_data['recommendation']}")
            logging.info(f"   Expected ROI: ${roi_data['expected_roi']:.2f}")
            logging.info(f"   Grading Cost: ${roi_data['grading_cost']:.2f}")
            logging.info(f"   Confidence: {roi_data['confidence']*100:.0f}%\n")
            
            # 7. NEW: Save to high value database
            high_value_comic = HighValueComic(
                issue_id=issue.id,
                estimated_raw_value=value_check['estimated_value'],
                estimated_graded_value=roi_data['estimated_graded_value'],
                value_reason=value_check['value_reason'],
                market_demand=value_check['market_demand'],
                gocollect_value=value_check['pricing_sources']['gocollect'],
                ebay_avg_value=value_check['pricing_sources']['ebay'],
                estimated_grade=grade,
                grade_label=grade_label,
                grade_confidence=roi_data['confidence'],
                expected_roi=roi_data['expected_roi'],
                grading_cost=roi_data['grading_cost'],
                cgc_recommendation='send' if roi_data['send_to_cgc'] else 'hold',
                recommendation_reason=roi_data['recommendation']
            )
            db.add(high_value_comic)
            db.commit()
            
            logging.info(f"✅ Saved to high-value comics database (ID: {high_value_comic.id})")
    
    except Exception as e:
        logging.error(f"Error processing {image_file['name']}: {e}", exc_info=True)
        db.rollback()
```

---

## 6. User Workflow

### Initial Scan
```
1. User scans comic image
2. System analyzes and grades
3. If high-value: Show ROI recommendation
4. User decides: Send to CGC / Hold / Sell raw
```

### After CGC Return
```
1. User receives comic back from CGC
2. User enters cert number + actual grade
3. System learns from variance
4. System adjusts future estimates
```

### Commands
```python
# Record user decision
track_cgc_decision(high_value_comic_id=123, decision='send')

# Process CGC return
result = process_cgc_return(
    cgc_cert_number='1234567890',
    actual_grade=9.4
)

# View learning metrics
print_learning_metrics()
```

---

## Success Metrics

1. **ROI Accuracy**: 75%+ of CGC submissions profitable (>$50 profit)
2. **Grade Accuracy**: ±0.5 grades 80% of the time
3. **Learning Rate**: Variance improves 10% per 50 submissions
4. **Cost Savings**: Avoid $1000+ in unprofitable grading fees annually

---

## Implementation Timeline

- **Week 1**: Database schema + high-value detection
- **Week 2**: ROI calculation + user notifications
- **Week 3**: CGC tracking workflow
- **Week 4**: Learning loop + metrics dashboard