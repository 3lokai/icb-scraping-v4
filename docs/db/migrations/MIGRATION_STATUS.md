# Migration Status Tracker

**Last Updated:** 2024-12-19  
**Maintained By:** Development Team  
**Purpose:** Track application status of all database migrations

---

## Migration Application Status

| # | Migration | Status | Applied Date | Verified By | Notes |
|---|-----------|--------|--------------|-------------|-------|
| 000 | Initial Schema Check | ⏸️ **PENDING VERIFICATION** | - | - | Pre-migration check script |
| 001 | Enhance Scraping Schema | ⏸️ **PENDING VERIFICATION** | - | - | Ready to apply |
| 002 | Add is_coffee Parameter | ⏸️ **PENDING VERIFICATION** | - | - | Ready to apply |
| 003 | Consolidate Grind Enum | ⏸️ **PENDING VERIFICATION** | - | - | Ready to apply |
| 004 | Brew Methods | ⏸️ **PENDING VERIFICATION** | - | - | Ready to apply - see MIGRATION_ORDER.md |
| 005 | Geographic Tables | ⏸️ **PENDING VERIFICATION** | - | - | Ready to apply - see MIGRATION_ORDER.md |
| 006 | Sensory Parameters | ⏸️ **PENDING VERIFICATION** | - | - | Ready to apply - see MIGRATION_ORDER.md |
| 007 | Enable Role Audit | ⏸️ **Deferred** | - | - | Deferred until roles needed - see PENDING_AFTER_456.md |

---

## Status Legend

- ✅ **Applied** - Migration executed and verified in database
- ⏸️ **Pending** - Migration file ready but not yet applied
- ⏸️ **Deferred** - Migration ready but intentionally not applied yet
- ❌ **Blocked** - Migration cannot be applied due to blockers
- ⚠️ **PENDING VERIFICATION** - Status unknown, verification required

---

## Verification Process

### Step 1: Run Verification Queries

Use queries from `MIGRATION_ORDER.md` to verify migration status:

```sql
-- Verify helper functions exist (from migrations 004, 005)
SELECT proname, pg_get_function_arguments(oid) as arguments
FROM pg_proc
WHERE proname IN (
    'format_brew_method_label',      -- Migration 004
    'get_or_create_region',           -- Migration 005
    'get_or_create_estate'           -- Migration 005
);

-- Verify rpc_upsert_variant has brew method handling (Migration 004)
SELECT 
    proname,
    pg_get_function_arguments(oid) as arguments,
    prosrc LIKE '%format_brew_method_label%' as has_brew_method_logic
FROM pg_proc
WHERE proname = 'rpc_upsert_variant';

-- Verify rpc_upsert_coffee has all parameters (Migrations 002, 005, 006)
SELECT 
    proname,
    pg_get_function_arguments(oid) as arguments
FROM pg_proc
WHERE proname = 'rpc_upsert_coffee';
```

### Step 2: Update Status

1. Execute verification queries
2. Document results in this file
3. Update `PENDING_AFTER_456.md` if applicable
4. Notify team of status changes

### Step 3: Document Issues

If verification fails or reveals issues:
1. Document in "Issues & Blockers" section below
2. Create action items in `COURSE_CORRECTION_2024-12-19.md`
3. Escalate to Senior Dev if needed

---

## Migration Dependencies

**Critical Path:**
- Migration 004 → Independent (can apply alone)
- Migration 005 → Independent (can apply alone)
- Migration 006 → **Depends on Migration 005** (geographic helper functions)

**Application Order (Recommended):**
1. Migration 004 (Brew Methods)
2. Migration 005 (Geographic Tables)
3. Migration 006 (Sensory Parameters - requires 005)

See `MIGRATION_ORDER.md` for detailed dependency information.

---

## Issues & Blockers

### Current Blockers

**None identified** - All migrations are ready to apply.

### Known Issues

**None** - If issues are discovered during verification, document here.

---

## Migration Application Workflow

### Before Applying

1. ✅ Review migration file and documentation
2. ✅ Verify prerequisites (previous migrations applied)
3. ✅ Backup database (if production)
4. ✅ Review risk assessment in migration file

### During Application

1. ✅ Apply migration via Supabase Dashboard/CLI
2. ✅ Monitor for errors or warnings
3. ✅ Review NOTICE messages (if any)

### After Applying

1. ✅ Run verification queries from `MIGRATION_ORDER.md`
2. ✅ Update status in this document
3. ✅ Update `PENDING_AFTER_456.md` if applicable
4. ✅ Document any issues or rollbacks
5. ✅ Notify team of status change

---

## Rollback Procedures

If a migration needs to be rolled back:

1. **Check migration file** for rollback script (commented at bottom)
2. **Backup database** before rollback
3. **Execute rollback** script carefully
4. **Verify** rollback success
5. **Update** this status document
6. **Document** rollback reason and process

**Note:** Some migrations (e.g., 003) have complex rollbacks. Consider restoring from backup instead.

---

## Related Documentation

- **MIGRATION_ORDER.md** - Migration dependencies and application order
- **PENDING_AFTER_456.md** - Pending items after migrations 004, 005, 006
- **COURSE_CORRECTION_2024-12-19.md** - Course correction plan and actions
- **README.md** - General migration documentation

---

## Change Log

| Date | Migration | Change | Updated By |
|------|-----------|--------|------------|
| 2024-12-19 | All | Initial status tracker created | Bob (Scrum Master) |
| 2024-12-19 | - | Course correction initiated | Bob (Scrum Master) |

---

**Next Review:** After verification queries executed

**Maintenance:** Update this document whenever migration status changes

---

*Last Updated: 2024-12-19*  
*Maintained By: Development Team*

