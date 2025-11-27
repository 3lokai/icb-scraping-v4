# Database Schema Alignment Report: Story 4.1

**Story:** 4.1 - Variant Data Extraction & Normalization  
**Date:** 2025-01-XX  
**Reviewer:** AI Dev Agent

## Executive Summary

The `normalize_variants()` function output **mostly aligns** with the database schema, with one **critical issue** that needs to be addressed in Story 4.3 (Variant Record Creation). The function correctly handles optional fields and follows the graceful degradation pattern, but variants with `weight_g = None` will fail database insertion.

## Field-by-Field Alignment

### ✅ Fully Aligned Fields

| Field | normalize_variants() | RPC Function | Database Schema | Status |
|-------|---------------------|--------------|-----------------|--------|
| `platform_variant_id` | `Optional[str]` | `p_platform_variant_id?: string` (optional) | `string, nullable` | ✅ **ALIGNED** |
| `sku` | `str` (empty string if missing) | `p_sku: string` (required) | `string, nullable` | ✅ **ALIGNED** - Empty string is valid |
| `pack_count` | `int` (defaults to 1) | `p_pack_count?: number` (optional, defaults to 1) | `number, NOT NULL` | ✅ **ALIGNED** - RPC handles default |
| `compare_at_price` | `Optional[float]` | `p_compare_at_price?: number` (optional) | `number, nullable` | ✅ **ALIGNED** |
| `in_stock` | `bool` (defaults to True) | `p_in_stock?: boolean` (optional) | `boolean, NOT NULL` | ✅ **ALIGNED** - RPC handles default |
| `stock_qty` | `Optional[int]` | `p_stock_qty?: number` (optional) | `number, nullable` | ✅ **ALIGNED** |
| `price` | `float` | Not in RPC (goes to `prices` table via Story 4.4) | `prices.price` | ✅ **ALIGNED** - Correct separation |

### ⚠️ Fields Requiring Downstream Handling

| Field | normalize_variants() | RPC Function | Database Schema | Issue | Resolution |
|-------|---------------------|--------------|-----------------|-------|------------|
| `weight_g` | `Optional[int]` (can be None) | `p_weight_g: number` (**REQUIRED**) | `number, NOT NULL` | ⚠️ **MISMATCH** - Function can return None, but DB requires NOT NULL | **Story 4.3 must filter out variants with `weight_g = None` before calling RPC** |
| `grind` | `Optional[str]` (can be None) | `p_grind?: grind_enum` (optional) | `grind_enum, NOT NULL` | ⚠️ **POTENTIAL ISSUE** - DB requires NOT NULL, but RPC allows optional | **RPC function likely has default value or Story 4.3 must provide default** |

### 📋 Fields Not in normalize_variants() Output (Added in Story 4.3)

| Field | Source | Status |
|-------|--------|--------|
| `coffee_id` | Added in Story 4.3 when creating variant records | ✅ **EXPECTED** |
| `currency` | Defaults to "INR" in Story 4.3 | ✅ **EXPECTED** |
| `source_raw` | Added in Story 4.3 from raw variant data | ✅ **EXPECTED** |

## Grind Enum Alignment

### Database Grind Enum Values (from `docs/db/enums.md`):
```
"whole", "filter", "espresso", "omni", "other", "turkish", 
"moka pot", "cold_brew", "aeropress", "channi", "coffee filter", 
"french press", "south indian filter", "pour over", "syphon"
```

### normalize_grind() Output Values:
The `normalize_grind()` function (from Story 1.10) maps platform values to these exact enum values. ✅ **ALIGNED**

**Verification:** All grind values returned by `normalize_variants()` → `normalize_grind()` match the database `grind_enum` values.

## Critical Issue: weight_g = None

### Problem
The `normalize_variants()` function can return variants with `weight_g = None` when:
- Weight cannot be extracted from variant title/name
- Shopify `grams` field is missing or invalid
- Weight extraction fails

However:
- Database schema requires `weight_g NOT NULL`
- RPC function requires `p_weight_g: number` (not optional)

### Impact
Variants with `weight_g = None` will **fail** when Story 4.3 tries to insert them via `rpc_upsert_variant()`.

### Resolution Required in Story 4.3
Story 4.3 (`create_variant_records()`) **MUST** filter out variants with `weight_g = None` before calling the RPC function:

```python
# In Story 4.3: create_variant_records()
for variant in normalized_variants:
    if variant.get("weight_g") is None or variant.get("weight_g") <= 0:
        _logger.warning(
            f"Skipping variant with invalid weight_g: {variant}",
            extra={"coffee_id": coffee_id}
        )
        continue  # Skip this variant
    
    # Proceed with RPC call
    variant_id = await rpc_calls.upsert_variant({
        "p_coffee_id": coffee_id,
        "p_weight_g": variant["weight_g"],  # Now guaranteed to be valid
        # ... other fields
    })
```

### Current Behavior (Acceptable)
The function correctly:
- Logs warnings for missing/invalid weight
- Returns `weight_g = None` for invalid variants
- Allows downstream code to handle validation

This follows the graceful degradation pattern specified in AC7.

## Grind Field: Optional vs NOT NULL

### Database Constraint
- `variants.grind` is `grind_enum NOT NULL` in the database schema

### RPC Function
- `p_grind?: grind_enum` is **optional** in the RPC function signature

### Resolution
The RPC function likely:
1. Has a default value (probably `"whole"` or `"other"`)
2. Or Story 4.3 must provide a default value when calling RPC

**Action Required:** Verify RPC function behavior or ensure Story 4.3 provides default grind value.

## Price Field Separation

### ✅ Correct Design
The `normalize_variants()` function correctly returns `price` as a separate field, which:
- Is stored in the `prices` table (not `variants` table)
- Is inserted via `rpc_insert_price()` in Story 4.4
- The `variants.price_current` is updated automatically via database trigger

This separation is **correct** and aligns with the database design.

## Summary

### ✅ Aligned (7 fields)
- `platform_variant_id`, `sku`, `pack_count`, `compare_at_price`, `in_stock`, `stock_qty`, `price` (correctly separated)

### ⚠️ Requires Downstream Handling (2 fields)
- `weight_g`: Story 4.3 must filter out `None` values before RPC call
- `grind`: Story 4.3 must provide default value or verify RPC default

### ✅ Expected Missing Fields (3 fields)
- `coffee_id`, `currency`, `source_raw`: Added in Story 4.3 (as designed)

## Recommendations

1. **Story 4.3 Implementation:**
   - Filter out variants with `weight_g = None` or `weight_g <= 0` before RPC call
   - Provide default `grind` value if `None` (e.g., `"whole"` or verify RPC default)
   - Add validation logging for filtered variants

2. **Documentation:**
   - Update Story 4.3 tech spec to explicitly state filtering requirement
   - Document default grind value behavior

3. **Testing:**
   - Story 4.3 tests should verify filtering of invalid variants
   - Story 4.3 tests should verify default grind handling

## Conclusion

The `normalize_variants()` function output **aligns with the database schema** with the understanding that:
- Invalid variants (missing `weight_g`) are correctly handled by graceful degradation
- Story 4.3 is responsible for filtering invalid variants before database insertion
- This separation of concerns is correct: normalization handles extraction, storage handles validation

**Status:** ✅ **ALIGNED** (with downstream filtering requirement)

