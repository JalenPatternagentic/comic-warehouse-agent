# Collectibility Multiplier System - Implementation Plan

## Overview
Value multiplier system that increases estimated comic value based on collectibility factors **independent of condition/grade**. These factors don't affect CGC grading but significantly impact market value and ROI calculations.

## Concept

```
Base Market Value × Collectibility Multipliers = Adjusted Market Value
```

**Example:**
- Amazing Spider-Man #300 base value: $400
- Low print run (1.15x) + Newsstand edition (1.25x) + Bronze Age (1.10x) = 1.58x multiplier
- Adjusted value: $400 × 1.58 = $632
- **CGC grade remains unchanged**, but higher value increases CGC ROI potential

## Workflow Integration

```
Vision Analysis → Base Grading → Market Value → Apply Collectibility Multipliers → Adjusted Value → ROI Calculation
```

## Collectibility Factors

### 1. Print Run / Scarcity (NEW)
```python
def calculate_print_run_multiplier(series: str, issue_number: str, year: int) -> dict:
    """
    Calculate value multiplier based on print run scarcity
    
    Print Run Tiers:
    - Ultra-Low (<10,000 copies): 2.0x-3.0x multiplier
    - Very Low (10k-50k): 1.5x-2.0x
    - Low (50k-100k): 1.15x-1.3x
    - Standard (100k-500k): 1.0x (no bonus)
    - High (500k+): 0.95x (slight penalty)
    
    Returns:
        {
            'multiplier': float,
            'print_run': int,  # Estimated copies printed
            'scarcity_level': str,
            'reason': str
        }
    """
    # Query print run database or estimate from era/publisher
    print_run = estimate_print_run(series, year)
    
    if print_run < 10000:
        multiplier = 2.5
        scarcity = 'ultra_rare'
        reason = f"Extremely limited print run (~{print_run:,} copies)"
    elif print_run < 50000:
        multiplier = 1.75
        scarcity = 'very_rare'
        reason = f"Very low print run (~{print_run:,} copies)"
    elif print_run < 100000:
        multiplier = 1.2
        scarcity = 'rare'
        reason = f"Limited print run (~{print_run:,} copies)"
    elif print_run < 500000:
        multiplier = 1.0
        scarcity = 'standard'
        reason = "Standard print run"
    else:
        multiplier = 0.95
        scarcity = 'common'
        reason = f"High print run (~{print_run:,} copies)"
    
    return {
        'multiplier': multiplier,
        'print_run': print_run,
        'scarcity_level': scarcity,
        'reason': reason
    }


def estimate_print_run(series: str, year: int) -> int:
    """
    Estimate print run based on era and series popularity
    
    Historical print run averages:
    - Golden Age (1938-1956): 200k-500k for major titles
    - Silver Age (1956-1970): 300k-600k peak
    - Bronze Age (1970-1985): 150k-400k (declining)
    - Copper Age (1985-1991): 50k-200k (crash period)
    - Modern Age (1992-2000): 20k-100k (speculation bubble burst)
    - Contemporary (2000+): 10k-50k (niche market)
    """
    if year < 1956:  # Golden Age
        base_run = 300000
    elif year < 1970:  # Silver Age
        base_run = 400000
    elif year < 1985:  # Bronze Age
        base_run = 250000
    elif year < 1992:  # Copper Age
        base_run = 150000
    elif year < 2000:  # Modern Age
        base_run = 60000
    else:  # Contemporary
        base_run = 30000
    
    # Adjust for series popularity
    popularity_multipliers = {
        'Amazing Spider-Man': 1.5,
        'Batman': 1.4,
        'Superman': 1.3,
        'X-Men': 1.6,
        'Avengers': 1.3,
        # Indie/small publishers
        'Independent Comics': 0.3,
    }
    
    multiplier = popularity_multipliers.get(series, 1.0)
    return int(base_run * multiplier)
```

### 2. Age / Era Bonus (NEW)
```python
def calculate_era_multiplier(publication_year: int) -> dict:
    """
    Calculate value multiplier based on comic age/era
    
    Era Classifications:
    - Golden Age (1938-1956): 2.0x-5.0x (extreme rarity)
    - Silver Age (1956-1970): 1.5x-2.5x (highly collectible)
    - Bronze Age (1970-1985): 1.1x-1.3x (growing demand)
    - Copper Age (1985-1991): 1.0x-1.1x (neutral/slight bonus)
    - Modern Age (1992-2000): 1.0x (no bonus)
    - Contemporary (2000+): 0.95x-1.0x (plentiful supply)
    
    Note: Older doesn't always mean more valuable, but age adds
    collectibility premium for key issues
    """
    current_year = 2025
    age = current_year - publication_year
    
    if publication_year < 1956:
        # Golden Age - exponential value
        multiplier = 3.0 + (age - 70) * 0.05  # Increases with age
        era = 'Golden Age'
        reason = f"Extremely rare {era} comic ({publication_year})"
        
    elif publication_year < 1970:
        # Silver Age - high collectibility
        multiplier = 1.8 + (age - 55) * 0.02
        era = 'Silver Age'
        reason = f"Highly collectible {era} comic ({publication_year})"
        
    elif publication_year < 1985:
        # Bronze Age - moderate bonus
        multiplier = 1.15
        era = 'Bronze Age'
        reason = f"{era} comic with growing collector demand"
        
    elif publication_year < 1992:
        # Copper Age - slight bonus
        multiplier = 1.05
        era = 'Copper Age'
        reason = f"{era} comic, pre-speculation crash"
        
    elif publication_year < 2000:
        # Modern Age - no bonus
        multiplier = 1.0
        era = 'Modern Age'
        reason = f"{era} comic, standard collectibility"
        
    else:
        # Contemporary - slight penalty
        multiplier = 0.98
        era = 'Contemporary'
        reason = f"Recent publication, widely available"
    
    return {
        'multiplier': multiplier,
        'era': era,
        'publication_year': publication_year,
        'age': age,
        'reason': reason
    }
```

### 3. Variants / Special Editions (NEW)
```python
def detect_variant_multiplier(cover_analysis: dict, series: str, issue_num: str) -> dict:
    """
    Detect and value variant covers, special editions
    
    Variant Types:
    - Retailer Incentive Variants (1:25, 1:50, 1:100 ratios): 2x-10x
    - Convention Exclusives: 1.5x-3x
    - Store Exclusives: 1.3x-2x
    - Second/Third Printings: 1.1x-1.5x (if first print sold out)
    - Newsstand vs Direct Market: 1.2x-1.5x (newsstand rarer)
    - Error/Recalled Editions: 2x-5x (extreme rarity)
    
    Returns:
        {
            'is_variant': bool,
            'variant_type': str,
            'multiplier': float,
            'rarity_ratio': str,  # e.g., "1:50"
            'reason': str
        }
    """
    # Check cover for variant indicators
    # Vision model should detect: "VARIANT", "INCENTIVE", ratios, publisher codes
    
    if not cover_analysis.get('is_variant', False):
        return {
            'is_variant': False,
            'variant_type': 'standard',
            'multiplier': 1.0,
            'rarity_ratio': '1:1',
            'reason': 'Standard edition'
        }
    
    variant_type = cover_analysis.get('variant_type', 'unknown')
    
    # Incentive variants (most valuable)
    if variant_type == 'retailer_incentive':
        ratio = cover_analysis.get('rarity_ratio', '1:25')
        if ratio == '1:100':
            multiplier = 8.0
        elif ratio == '1:50':
            multiplier = 5.0
        elif ratio == '1:25':
            multiplier = 3.0
        else:
            multiplier = 2.0
        reason = f"Retailer incentive variant ({ratio} ratio)"
    
    # Convention/Store exclusives
    elif variant_type == 'convention_exclusive':
        multiplier = 2.5
        reason = "Convention exclusive variant"
    
    elif variant_type == 'store_exclusive':
        multiplier = 1.8
        reason = "Store exclusive variant"
    
    # Newsstand edition (rarer than direct market in modern era)
    elif variant_type == 'newsstand' and cover_analysis.get('year', 2000) > 1985:
        multiplier = 1.4
        reason = "Newsstand edition (scarcer than direct market)"
    
    # Second/Third printing
    elif variant_type in ['second_printing', 'third_printing']:
        if cover_analysis.get('first_print_sold_out', False):
            multiplier = 1.3
            reason = f"{variant_type.replace('_', ' ').title()} (first sold out)"
        else:
            multiplier = 1.05
            reason = f"{variant_type.replace('_', ' ').title()}"
    
    else:
        multiplier = 1.15
        reason = f"Variant cover ({variant_type})"
    
    return {
        'is_variant': True,
        'variant_type': variant_type,
        'multiplier': multiplier,
        'rarity_ratio': cover_analysis.get('rarity_ratio', 'N/A'),
        'reason': reason
    }
```

### 4. Errors & Misprints (NEW)
```python
def detect_printing_error_multiplier(defects: list, series: str, issue: str) -> dict:
    """
    Detect valuable printing errors (different from condition defects!)
    
    Error Types (INCREASE value):
    - Upside-down cover: 3x-10x (extreme rarity)
    - Missing/wrong color: 2x-5x
    - Inverted pages: 2x-4x
    - Missing staples (factory): 1.5x-2x
    - Double print: 1.5x-3x
    - Missing panels/pages (factory): 2x-5x
    
    Important: These are MANUFACTURING errors, not damage!
    Vision model must distinguish between:
    - Printing error (valuable) vs handling damage (grade penalty)
    
    Returns:
        {
            'has_error': bool,
            'error_type': str,
            'multiplier': float,
            'reason': str,
            'is_known_error': bool  # Documented error run
        }
    """
    known_errors = KNOWN_ERROR_DATABASE.get(f"{series}_{issue}", [])
    
    detected_errors = []
    max_multiplier = 1.0
    
    for defect in defects:
        if defect.get('is_manufacturing_error', False):
            error_type = defect['type']
            
            if error_type == 'upside_down_cover':
                multiplier = 7.0
                reason = "Extremely rare upside-down cover error"
                
            elif error_type == 'missing_color':
                multiplier = 3.5
                reason = "Rare missing color printing error"
                
            elif error_type == 'inverted_pages':
                multiplier = 3.0
                reason = "Inverted interior pages error"
                
            elif error_type == 'double_print':
                multiplier = 2.5
                reason = "Double print strike error"
                
            elif error_type == 'factory_unstapled':
                multiplier = 1.8
                reason = "Factory unstapled error (not damage)"
                
            else:
                multiplier = 1.5
                reason = f"Manufacturing error: {error_type}"
            
            detected_errors.append({
                'type': error_type,
                'multiplier': multiplier,
                'reason': reason
            })
            
            max_multiplier = max(max_multiplier, multiplier)
    
    if detected_errors:
        # Check if this is a known/documented error
        is_documented = any(e['type'] in known_errors for e in detected_errors)
        
        return {
            'has_error': True,
            'error_type': detected_errors[0]['type'],
            'multiplier': max_multiplier,
            'reason': detected_errors[0]['reason'],
            'is_known_error': is_documented,
            'all_errors': detected_errors
        }
    
    return {
        'has_error': False,
        'error_type': None,
        'multiplier': 1.0,
        'reason': 'No manufacturing errors detected',
        'is_known_error': False
    }


# Known error database (to expand over time)
KNOWN_ERROR_DATABASE = {
    'Amazing Spider-Man_1': [
        'missing_color',  # Some copies missing green ink
    ],
    'Batman_404': [
        'inverted_pages',  # Known page inversion run
    ],
    # Add documented errors as discovered
}
```

## Combined Multiplier Calculation (NEW)

```python
def calculate_total_collectibility_multiplier(
    series: str,
    issue_number: str,
    publication_year: int,
    cover_analysis: dict,
    defects: list
) -> dict:
    """
    Combine ALL collectibility factors into final multiplier
    
    IMPORTANT: These multipliers are INDEPENDENT of CGC grade
    - Grade affects condition-based value
    - Collectibility affects base market value
    - Final value = (Base Value × Collectibility) × Grade Premium
    
    Returns:
        {
            'total_multiplier': float,
            'base_multiplier': float,
            'factors': list,  # All contributing factors
            'adjusted_value': float,
            'explanation': str
        }
    """
    factors = []
    total_multiplier = 1.0
    
    # 1. Print Run / Scarcity
    print_run = calculate_print_run_multiplier(series, issue_number, publication_year)
    if print_run['multiplier'] != 1.0:
        factors.append({
            'factor': 'Print Run',
            'multiplier': print_run['multiplier'],
            'reason': print_run['reason']
        })
        total_multiplier *= print_run['multiplier']
    
    # 2. Age / Era
    era = calculate_era_multiplier(publication_year)
    if era['multiplier'] != 1.0:
        factors.append({
            'factor': era['era'],
            'multiplier': era['multiplier'],
            'reason': era['reason']
        })
        total_multiplier *= era['multiplier']
    
    # 3. Variants / Special Editions
    variant = detect_variant_multiplier(cover_analysis, series, issue_number)
    if variant['is_variant']:
        factors.append({
            'factor': 'Variant',
            'multiplier': variant['multiplier'],
            'reason': variant['reason']
        })
        total_multiplier *= variant['multiplier']
    
    # 4. Printing Errors
    errors = detect_printing_error_multiplier(defects, series, issue_number)
    if errors['has_error']:
        factors.append({
            'factor': 'Printing Error',
            'multiplier': errors['multiplier'],
            'reason': errors['reason']
        })
        total_multiplier *= errors['multiplier']
    
    # Generate explanation
    if len(factors) == 0:
        explanation = "Standard edition, no collectibility bonuses"
    else:
        factor_desc = ', '.join([f"{f['factor']} ({f['multiplier']:.2f}x)" for f in factors])
        explanation = f"Collectibility multipliers: {factor_desc}"
    
    return {
        'total_multiplier': round(total_multiplier, 2),
        'base_multiplier': 1.0,
        'factors': factors,
        'explanation': explanation
    }
```

## Integration into Value Detection

### Updated `is_high_value_comic()`:
```python
def is_high_value_comic(
    series_title: str,
    issue_number: str,
    publication_year: int,
    pricing_data: dict,
    cover_analysis: dict,
    defects: list
) -> dict:
    """
    Enhanced value detection with collectibility multipliers
    """
    # Get base market value from pricing APIs
    base_value = pricing_data.get('average_value', 0)
    
    # Apply collectibility multipliers (INDEPENDENT of grade)
    collectibility = calculate_total_collectibility_multiplier(
        series=series_title,
        issue_number=issue_number,
        publication_year=publication_year,
        cover_analysis=cover_analysis,
        defects=defects
    )
    
    # Adjusted value BEFORE grading premium
    adjusted_value = base_value * collectibility['total_multiplier']
    
    # Determine if high value (threshold: $100)
    is_high_value = adjusted_value >= 100
    
    # Build detailed value breakdown
    value_breakdown = {
        'base_market_value': base_value,
        'collectibility_multiplier': collectibility['total_multiplier'],
        'collectibility_factors': collectibility['factors'],
        'adjusted_value': adjusted_value,
        'value_explanation': collectibility['explanation']
    }
    
    return {
        'is_high_value': is_high_value,
        'estimated_value': adjusted_value,
        'value_breakdown': value_breakdown,
        'collectibility': collectibility
    }
```

## Enhanced Value Display

```python
def display_value_analysis(value_data: dict):
    """
    Show detailed value breakdown to user
    
    Example Output:
    ════════════════════════════════════════════════════════
    💰 VALUE ANALYSIS
    ════════════════════════════════════════════════════════
    Comic: Amazing Spider-Man #300 (1988)
    
    Base Market Value:           $400.00
    
    📊 COLLECTIBILITY FACTORS:
      ✨ Newsstand Edition:       1.25x   (+$100.00)
      📅 Bronze Age:              1.15x   (+$ 60.00)
      🎲 Low Print Run:           1.10x   (+$ 40.00)
    ────────────────────────────────────────────────────────
    Collectibility Multiplier:   1.58x
    Adjusted Market Value:       $632.00
    
    Note: Value shown is for UNGRADED comic
          CGC grading may add 10-50% premium
    ════════════════════════════════════════════════════════
    """
    print("\n" + "="*60)
    print("💰 VALUE ANALYSIS")
    print("="*60)
    
    breakdown = value_data['value_breakdown']
    
    print(f"Base Market Value: ${breakdown['base_market_value']:>10.2f}")
    
    if breakdown['collectibility_factors']:
        print("\n📊 COLLECTIBILITY FACTORS:")
        for factor in breakdown['collectibility_factors']:
            bonus = breakdown['base_market_value'] * (factor['multiplier'] - 1)
            print(f"  • {factor['factor']:<20} {factor['multiplier']:.2f}x  (+${bonus:>7.2f})")
            print(f"    {factor['reason']}")
        
        print("-"*60)
        print(f"Collectibility Multiplier:   {breakdown['collectibility_multiplier']:.2f}x")
        print(f"Adjusted Market Value:     ${breakdown['adjusted_value']:>10.2f}")
        
        print("\nℹ️  Note: CGC grading may add 10-50% premium to this value")
    else:
        print("\nStandard edition, no collectibility bonuses")
    
    print("="*60 + "\n")
```

## Database Schema Updates

Add to `high_value_comics` table:
```python
class HighValueComic(Base):
    # ... existing fields ...
    
    # Collectibility factors
    print_run_estimate = Column(Integer)
    scarcity_level = Column(String)
    publication_era = Column(String)
    is_variant = Column(Boolean, default=False)
    variant_type = Column(String)
    has_printing_error = Column(Boolean, default=False)
    error_type = Column(String)
    
    # Multipliers
    print_run_multiplier = Column(Numeric(4, 2))
    era_multiplier = Column(Numeric(4, 2))
    variant_multiplier = Column(Numeric(4, 2))
    error_multiplier = Column(Numeric(4, 2))
    total_collectibility_multiplier = Column(Numeric(4, 2))
    
    # Value tracking
    base_market_value = Column(Numeric(10, 2))
    adjusted_market_value = Column(Numeric(10, 2))  # After collectibility
```

## Success Metrics

1. **Accuracy**: Collectibility multipliers within 20% of actual market premiums
2. **Detection Rate**: 95%+ detection of variants and known errors
3. **ROI Impact**: 30% increase in profitable CGC submissions by identifying high-multiplier comics
4. **Learning**: Multipliers adjust based on actual sale prices

## Timeline

- **Week 1**: Implement print run and era multipliers
- **Week 2**: Add variant detection system
- **Week 3**: Build printing error database and detection
- **Week 4**: Integrate into value pipeline and test with real data