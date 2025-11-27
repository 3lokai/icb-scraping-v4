# RPC Function Misalignments Report

**Date:** 2024-12-19  
**Scope:** Stories 1.6 and 1.7 RPC function wrappers  
**Checked Against:** `docs/db/rpc.md` and `docs/db/tables.md`

## Executive Summary

**2 Misalignments Found:**
1. ❌ `p_is_primary` in `rpc_upsert_coffee_image` - Does not exist
2. ❌ `p_compare_at_price` in `rpc_insert_price` - Does not exist

---

## Detailed Misalignments

### 1. ❌ `p_is_primary` in `rpc_upsert_coffee_image`

**Status:** Documentation Error

**Where Found:**
- Story 1.7: Lines 47, 252, 447
- Implementation: `src/database/rpc_calls.py:482, 509`
- Tests: `tests/unit/test_rpc_calls_data_operations.py:500`

**Database Verification:**
- ❌ `docs/db/rpc.md:124-138` - `rpc_upsert_coffee_image` does NOT list `p_is_primary`
- ❌ `docs/db/tables.md:234-252` - `coffee_images` table does NOT have `is_primary` column

**Actual RPC Parameters (from `docs/db/rpc.md:124-138`):**
```sql
rpc_upsert_coffee_image(
  p_alt?: string,
  p_coffee_id: string,
  p_content_hash?: string,
  p_height?: number,
  p_imagekit_url?: string,
  p_sort_order?: number,
  p_source_raw?: Json,
  p_url: string,
  p_width?: number
) -> string
```

**Impact:**
- Parameter will be passed through but ignored by RPC function
- No error thrown, but misleading documentation
- Users may think they're setting a primary image flag, but it has no effect

**Action Required:**
- Remove `p_is_primary` from Story 1.7 documentation (3 locations)
- Remove `p_is_primary` from `src/database/rpc_calls.py` docstring (line 482)
- Remove `p_is_primary` from `src/database/rpc_calls.py` example (line 509)
- Remove `p_is_primary` from test cases if present

---

### 2. ❌ `p_compare_at_price` in `rpc_insert_price`

**Status:** Documentation Error

**Where Found:**
- Story 1.7: Lines 60, 258, 597
- Implementation: `src/database/rpc_calls.py:597`
- Tests: `tests/unit/test_rpc_calls_data_operations.py:607`

**Database Verification:**
- ❌ `docs/db/rpc.md:203-215` - `rpc_insert_price` does NOT list `p_compare_at_price`
- ❌ `docs/db/tables.md:112-127` - `prices` table does NOT have `compare_at_price` column
- ✅ `docs/db/tables.md:98` - `variants` table HAS `compare_at_price` column (but this is for variants, not prices)

**Actual RPC Parameters (from `docs/db/rpc.md:203-215`):**
```sql
rpc_insert_price(
  p_currency?: string,
  p_is_sale?: boolean,
  p_price: number,
  p_scraped_at?: string,
  p_source_raw?: Json,
  p_source_url?: string,
  p_variant_id: string
) -> string
```

**Note:** `p_compare_at_price` exists in `rpc_upsert_variant` (line 172), but NOT in `rpc_insert_price`.

**Impact:**
- Parameter will be passed through but ignored by RPC function
- No error thrown, but misleading documentation
- Users may think they're setting compare_at_price for price records, but it has no effect
- `compare_at_price` belongs to variants, not individual price records

**Action Required:**
- Remove `p_compare_at_price` from Story 1.7 `insert_price` documentation (3 locations)
- Remove `p_compare_at_price` from `src/database/rpc_calls.py` `insert_price` docstring (line 597)
- Remove `p_compare_at_price` from test cases for `insert_price` (line 607)

---

## Verified Alignments ✅

### Story 1.6 Functions

#### `rpc_scrape_run_start`
- ✅ All parameters match
- ✅ Return type matches
- ✅ Source ID reference correctly documented

#### `rpc_scrape_run_finish`
- ✅ All parameters match
- ✅ Status enum values match (`ok`, `partial`, `fail`)
- ✅ Stats parameter type matches (Json/Dict)

### Story 1.7 Functions

#### `rpc_upsert_coffee`
- ✅ All 12 required parameters match
- ✅ All 24 optional parameters match (including `p_is_coffee`)
- ✅ Return type matches

#### `rpc_upsert_variant`
- ✅ All 3 required parameters match
- ✅ All 9 optional parameters match (including `p_compare_at_price` - this one is correct!)
- ✅ Return type matches
- ✅ Conflict resolution correctly documented

#### `rpc_upsert_coffee_image`
- ✅ All 2 required parameters match
- ✅ 7 of 8 optional parameters match (excluding `p_is_primary`)
- ✅ Return type matches
- ✅ Parameter name mapping correct (`p_url`, `p_alt`)

#### `rpc_insert_price`
- ✅ 2 of 3 required parameters match (excluding intentional `p_currency` requirement)
- ✅ 4 of 5 optional parameters match (excluding `p_compare_at_price`)
- ✅ Return type matches

---

## Summary Table

| Function | Parameter | Story/Impl | Database | Status |
|----------|-----------|------------|----------|--------|
| `rpc_upsert_coffee_image` | `p_is_primary` | ✅ Listed | ❌ Not in RPC | ❌ **MISMATCH** |
| `rpc_insert_price` | `p_compare_at_price` | ✅ Listed | ❌ Not in RPC | ❌ **MISMATCH** |
| `rpc_insert_price` | `p_currency` | ✅ Required | ⚠️ Optional | ⚠️ **Intentional** |

---

## Recommendations

### Immediate Actions

1. **Remove `p_is_primary` from:**
   - Story 1.7 documentation (lines 47, 252, 447)
   - `src/database/rpc_calls.py` docstring (line 482)
   - `src/database/rpc_calls.py` example (line 509)
   - Test cases if present

2. **Remove `p_compare_at_price` from `insert_price`:**
   - Story 1.7 documentation (lines 60, 258, 597)
   - `src/database/rpc_calls.py` docstring (line 597)
   - Test cases (line 607)

### Note on `p_compare_at_price`

- ✅ `p_compare_at_price` **IS VALID** for `rpc_upsert_variant` (line 172 in `docs/db/rpc.md`)
- ❌ `p_compare_at_price` **IS NOT VALID** for `rpc_insert_price`
- The confusion likely comes from `compare_at_price` being a column in the `variants` table, not the `prices` table

### Testing Impact

- Tests that use `p_compare_at_price` with `insert_price()` will pass (parameter is ignored)
- Tests that use `p_is_primary` with `upsert_coffee_image()` will pass (parameter is ignored)
- However, these tests don't actually verify the intended behavior

---

## Conclusion

**Total Misalignments:** 2
- Both are documentation errors where parameters are listed but don't exist in the RPC functions
- Both parameters will be silently ignored (no errors thrown)
- Both should be removed from documentation to prevent confusion

**Alignment Status:**
- Story 1.6: ✅ Fully Aligned
- Story 1.7: ⚠️ Mostly Aligned (2 documentation errors)

