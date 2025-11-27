# Sprint Planning - ICB Scraping System v4

**Date:** 2025-01-XX  
**Facilitator:** Bob (Scrum Master)  
**Sprint Focus:** Epic 3 Preparation & Planning

---

## Executive Summary

Epic 2 (HTML Verification & Coffee Classification) is complete with all 7 stories delivered. The team is ready to begin Epic 3 (LLM-Based Data Extraction) after completing 3 critical preparation tasks identified in the Epic 2 retrospective.

**Sprint Goal:** Complete Epic 3 preparation tasks and create Epic 3 tech context to enable story drafting.

---

## Current Sprint Status

### Completed Epics

**Epic 1: Foundation - Project Setup & Platform Adapters** ✅
- **Status:** Complete
- **Stories:** 12/12 done
- **Retrospective:** Completed
- **Key Deliverables:** Platform adapters (Shopify, WooCommerce), database integration, RPC wrappers, data normalizers

**Epic 2: HTML Verification & Coffee Classification** ✅
- **Status:** Complete
- **Stories:** 7/7 done
- **Retrospective:** Completed (2025-11-20)
- **Key Deliverables:** Async HTML scraping (Crawl4ai), early coffee classification, Supabase Storage integration, availability verification
- **Key Achievement:** 30-50% cost reduction through early classification filtering

### Next Epic: Epic 3 - LLM-Based Data Extraction

**Epic Goal:** Extract structured product data (P0/P1/P2 fields) using DeepSeek LLM from HTML content.

**Status:** Pending tech context creation (required before story drafting)

**Stories:**
- 3.1: LLM Extraction for P0 Fields (roast level, process, bean species)
- 3.2: LLM Extraction for P1 Fields (flavor notes, regions, tags)
- 3.3: LLM Extraction for P2 Fields (crop year, sensory params, brew methods)
- 3.4: Apply Enrichments to Coffee Records

---

## Epic 3 Preparation Tasks

### Critical Path Items (Must Complete Before Story 3.1)

**1. Review Extraction Cache Strategy**
- **Owner:** Elena (Junior Dev) + Charlie (Senior Dev)
- **Estimated Effort:** 1 hour
- **Description:** Understand extraction cache key generation strategy: `md5(f"{html_content[:2000]}{name}{description[:500]}".encode())` - includes HTML content for detailed extraction (different from classification cache which uses API data only)
- **Deadline:** Before Story 3.1 start
- **Status:** Pending

**2. Verify Markdown Usage in Epic 3**
- **Owner:** Charlie (Senior Dev)
- **Estimated Effort:** 30 minutes
- **Description:** Verify Epic 3 LLM extractor uses `markdown` from Crawl4ai (not raw HTML) to reduce token costs by 40-60%
- **Deadline:** Before Story 3.1 start
- **Status:** Pending

**3. Review Enrichments Table Usage Pattern**
- **Owner:** Elena (Junior Dev) + Charlie (Senior Dev)
- **Estimated Effort:** 1 hour
- **Description:** Review `enrichments` table schema and direct client call pattern (not RPC). Understand confidence scores and field mapping. Pattern: `.table('enrichments').insert().execute()`
- **Deadline:** Before Story 3.1 start
- **Status:** Pending

**Total Critical Prep Effort:** ~2.5 hours (less than 1 day)

### Parallel Preparation (Can Happen During Early Stories)

**1. Integration Test Infrastructure**
- **Owner:** Dana (QA Engineer)
- **Estimated Effort:** 4-6 hours
- **Description:** Set up integration test framework for full pipeline: classification → filtering → HTML fetch → extraction
- **Timing:** Can start during Epic 3, complete before Story 3.4

**2. Classification Accuracy Tracking Design**
- **Owner:** Dana (QA Engineer) + Alice (Product Owner)
- **Estimated Effort:** 2-3 hours
- **Description:** Design metrics for tracking classification accuracy (false positives/negatives)
- **Timing:** Can complete during Epic 3 or Epic 6

---

## Sprint Plan

### Phase 1: Preparation Sprint (Est: <1 day)
**Goal:** Complete all critical path items to unblock Epic 3

**Tasks:**
1. ✅ Sprint planning complete
2. ⏳ Review extraction cache strategy (Elena + Charlie)
3. ⏳ Verify markdown usage (Charlie)
4. ⏳ Review enrichments table usage (Elena + Charlie)

**Success Criteria:**
- All 3 critical path items completed
- Team understands extraction cache strategy
- Markdown usage confirmed for Epic 3
- Enrichments table pattern documented

### Phase 2: Epic 3 Tech Context Creation
**Goal:** Create comprehensive technical context for Epic 3

**Workflow:** `epic-tech-context` (SM agent)
- Input: PRD, Architecture, Epic 3 stories from `epics.md`
- Output: Epic 3 technical specification document
- Location: `docs/sprint-artifacts/` or `docs/`

**Prerequisites:**
- All Phase 1 tasks complete
- Epic 3 stories reviewed from `epics.md`

**Success Criteria:**
- Epic 3 tech context document created
- Technical decisions documented
- Story dependencies clarified
- Epic status updated to "contexted" in `sprint-status.yaml`

### Phase 3: Story Drafting (After Tech Context)
**Goal:** Begin drafting Epic 3 stories

**Workflow:** `create-story` (SM agent)
- Start with Story 3.1 (LLM Extraction for P0 Fields)
- Follow story creation workflow
- Update sprint status as stories are drafted

---

## Dependencies & Blockers

### Dependencies
- **Epic 2 Complete:** ✅ All stories done, retrospective completed
- **Epic 2 Retrospective:** ✅ Completed, preparation tasks identified
- **Epic 3 Tech Context:** ⏳ Pending (requires Phase 1 completion)

### Blockers
- **None identified**

### Risks
- **None identified** - Epic 2 completion was smooth, patterns well-established

---

## Team Capacity & Velocity

### Previous Sprint Performance
- **Epic 1:** 12 stories completed successfully
- **Epic 2:** 7 stories completed successfully
- **Velocity:** Consistent, high-quality delivery

### Current Sprint Capacity
- **Team:** Ready for Epic 3
- **Technical Debt:** Low (well-structured codebase from Epic 1 & 2)
- **Blockers:** None
- **Preparation Effort:** Minimal (~2.5 hours)

---

## Key Learnings from Epic 2

1. **Early Filtering Success:** Classifying products before HTML fetching reduces costs by 30-50%
2. **Async Pattern Maturity:** Async/await patterns well-established, ready for Epic 3
3. **Multi-Layer Caching:** Classification cache strategy maximizes cache hits
4. **Graceful Degradation:** Storage upload fallback pattern ensures reliability
5. **Cost Optimization:** Early classification, markdown for LLM, and caching all contribute to savings

---

## Action Items

### Immediate (This Sprint)
- [ ] Complete extraction cache strategy review (Elena + Charlie)
- [ ] Verify markdown usage in Epic 3 (Charlie)
- [ ] Review enrichments table usage pattern (Elena + Charlie)
- [ ] Create Epic 3 tech context document (SM)

### Next Sprint
- [ ] Draft Story 3.1 (LLM Extraction for P0 Fields)
- [ ] Begin integration test infrastructure (Dana)
- [ ] Start Epic 3 development after tech context complete

---

## Sprint Commitments

**Team commits to:**
1. Completing all 3 critical path preparation tasks this sprint
2. Creating Epic 3 tech context document
3. Beginning Epic 3 story drafting after tech context complete

**Estimated Timeline:**
- Preparation tasks: <1 day
- Tech context creation: 1-2 days
- Story drafting: Ongoing after tech context

---

## Next Steps

1. **Assign Preparation Tasks**
   - Elena + Charlie: Extraction cache review
   - Charlie: Markdown usage verification
   - Elena + Charlie: Enrichments table review

2. **Schedule Tech Context Creation**
   - After preparation tasks complete
   - Use `epic-tech-context` workflow

3. **Update Sprint Status**
   - Track preparation task completion
   - Update Epic 3 status when tech context created

---

## Sprint Planning Closure

**Sprint Planning Status:** ✅ **COMPLETE**

**Sprint Goal:** Complete Epic 3 preparation tasks and create Epic 3 tech context to enable story drafting.

**Team Readiness:** ✅ **READY** - Epic 2 complete, preparation tasks identified, no blockers

**Next Action:** Assign preparation tasks and begin execution.

---

*Generated: 2025-01-XX*  
*Sprint Planning Type: Epic Transition Planning*  
*Facilitator: Bob (Scrum Master)*

