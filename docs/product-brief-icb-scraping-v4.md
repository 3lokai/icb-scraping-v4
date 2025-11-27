# Product Brief: ICB Scraping System v4

**Date:** 2024-12-19  
**Author:** GT  
**Context:** Greenfield Project  
**Status:** Strategic Vision Document

---

## Executive Summary

The ICB Scraping System v4 is an automated data collection platform that eliminates manual product data entry for the Indian Coffee Beans directory. The system automatically scrapes, extracts, and normalizes product information from 120-150 Indian specialty coffee roaster websites, enabling the directory to maintain accurate, up-to-date product catalogs without human intervention.

**The Core Problem:** Manual data entry for 120-150 roasters is time-consuming (40+ hours/month), error-prone, and cannot scale with frequent product updates and price changes.

**The Solution:** An intelligent scraping system that uses LLM-powered extraction to automatically collect structured product data from Shopify and WooCommerce platforms, with comprehensive monitoring and manual correction capabilities.

**The Impact:** Eliminates manual data entry, enables weekly price monitoring, improves data accuracy to 95%+, and scales efficiently from 120 to 200+ roasters.

---

## Core Vision

### Problem Statement

The Indian Coffee Beans directory currently requires manual data entry and updates for 120-150 roaster websites. This process creates significant operational challenges:

**Current Pain Points:**
- **Time-Consuming:** Manual data entry takes 40+ hours per month
- **Error-Prone:** Human errors in data entry, normalization, and formatting
- **Not Scalable:** Cannot keep up with frequent product updates, new product launches, and price changes
- **Inconsistent:** Different data formats and structures across roasters lead to inconsistent data quality
- **Reactive:** Data updates happen only when manually triggered, missing time-sensitive information like price changes

**Why This Matters:**
- The directory serves as a critical resource for coffee enthusiasts and buyers
- Accurate, up-to-date product information is essential for user trust
- Price monitoring enables competitive analysis and market insights
- Manual processes limit the directory's ability to scale and grow

### Problem Impact

**Quantified Impact:**
- **Time Cost:** 40+ hours/month spent on manual data entry
- **Accuracy Cost:** Human errors lead to incorrect product information, affecting user trust
- **Opportunity Cost:** Cannot track price changes in real-time, missing competitive insights
- **Scalability Limit:** Current process cannot support growth beyond 150 roasters

**Business Impact:**
- Manual processes prevent the directory from scaling efficiently
- Data freshness issues reduce user engagement and trust
- Lack of price monitoring limits competitive intelligence
- Resource constraints prevent focus on higher-value activities

### Why Existing Solutions Fall Short

**Generic Scraping Tools:**
- Cannot handle platform-specific variations (Shopify vs WooCommerce)
- Lack intelligent extraction for unstructured product attributes
- No built-in normalization for coffee-specific data (roast levels, processes, grind types)
- Require significant manual configuration per roaster

**Manual Data Entry:**
- Not scalable beyond current roaster count
- Error-prone and time-consuming
- Cannot track changes over time (price history)
- Reactive rather than proactive

**Custom Solutions:**
- Expensive to build and maintain
- Require deep technical expertise
- Difficult to adapt to platform changes
- Lack monitoring and error handling capabilities

### Proposed Solution

An intelligent, multi-platform scraping system that:

1. **Automatically Discovers Products** via public APIs (Shopify/WooCommerce)
2. **Verifies Product Availability** through HTML page scraping
3. **Extracts Structured Data** using LLM-powered extraction for complex attributes
4. **Normalizes Data** to consistent schema (weights, prices, enums)
5. **Stores Data** in Supabase database with proper relationships
6. **Monitors Operations** via Streamlit dashboard with error tracking
7. **Enables Manual Corrections** for edge cases and quality assurance

**Key Capabilities:**
- **Multi-Platform Support:** Handles Shopify (60-70%) and WooCommerce (30-40%) roasters
- **Intelligent Extraction:** Uses DeepSeek LLM to extract unstructured data (roast levels, processes, flavor notes)
- **Automated Scheduling:** Monthly full cadence runs and weekly price cadence runs
- **Product Filtering:** Automatically identifies and filters out non-coffee products (merchandise, gift hampers)
- **Error Handling:** Comprehensive error tracking, retry logic, and Slack alerts
- **Manual Override:** Dashboard-based manual data correction for edge cases

### Key Differentiators

**1. Coffee-Specific Intelligence**
- Understands coffee product attributes (roast levels, processes, grind types)
- Automatically filters non-coffee products
- Normalizes coffee-specific data to consistent enums

**2. LLM-Powered Extraction**
- Extracts unstructured data from HTML using DeepSeek LLM
- Handles variations in product descriptions and formats
- Caches extraction results to reduce costs

**3. Multi-Platform Adaptability**
- Platform-specific adapters for Shopify and WooCommerce
- Handles different API structures and data formats
- Adapts to platform-specific quirks and variations

**4. Operational Excellence**
- Comprehensive monitoring dashboard
- Error tracking and alerting
- Manual correction capabilities
- Historical tracking of changes

**5. Scalable Architecture**
- Designed to handle 120-150 roasters initially
- Scales to 200+ roasters without major refactoring
- Efficient processing with concurrency control

---

## Target Users

### Primary Users

**Data Team Members**
- **Profile:** Team members responsible for maintaining product data in the directory
- **Current Workflow:** Manual data entry from roaster websites, spreadsheet management, periodic updates
- **Pain Points:** 
  - Time-consuming manual data entry
  - Difficulty tracking product changes
  - Errors in data normalization
  - Cannot scale to more roasters
- **Goals:**
  - Eliminate manual data entry
  - Ensure data accuracy and consistency
  - Track product changes automatically
  - Scale to more roasters efficiently

**Operations Team Members**
- **Profile:** Team members responsible for system operations and monitoring
- **Current Workflow:** Manual monitoring, error detection, troubleshooting
- **Pain Points:**
  - Lack of visibility into scraping operations
  - Difficulty identifying and fixing errors
  - No automated alerting for issues
- **Goals:**
  - Real-time visibility into scraping runs
  - Automated error detection and alerting
  - Ability to manually trigger runs
  - Historical tracking of operations

### Secondary Users

**Product Team Members**
- **Profile:** Team members responsible for product quality and user experience
- **Needs:** Ability to manually correct data when automated extraction fails
- **Goals:** Ensure data quality, fix edge cases, maintain user trust

**Business Stakeholders**
- **Profile:** Decision-makers who need insights into operations and data quality
- **Needs:** High-level metrics, success indicators, ROI visibility
- **Goals:** Understand system performance, validate business value, make informed decisions

### User Journey

**Data Team Journey:**
1. **Before:** Manually visits roaster websites → Copies product data → Enters into directory → Normalizes data → Updates periodically
2. **After:** System automatically discovers products → Extracts data → Normalizes → Stores → Data team reviews dashboard → Manually corrects edge cases only

**Operations Team Journey:**
1. **Before:** No visibility → Discovers errors reactively → Manually investigates → Fixes issues → No historical tracking
2. **After:** Dashboard shows real-time status → Automated alerts for errors → Historical tracking → Manual triggers for specific roasters → Comprehensive error logs

---

## Success Metrics

### Business Objectives

**Primary Objectives:**
1. **Eliminate Manual Data Entry** - Reduce manual data entry time from 40+ hours/month to <2 hours/month (95% reduction)
2. **Improve Data Accuracy** - Achieve 95%+ accuracy for critical product fields (P0)
3. **Enable Price Monitoring** - Track price changes weekly for all roasters
4. **Scale Efficiently** - Support growth from 120 to 200+ roasters without major refactoring
5. **Operational Excellence** - Achieve <5% error rate per scraping run

**Success Criteria:**
- System processes 120-150 roasters automatically
- Monthly full cadence runs complete successfully in <24 hours
- Weekly price cadence runs track price changes
- Data accuracy of 95%+ for P0 fields
- Error rate of <5% per run
- Manual intervention required for <10% of products

### Key Performance Indicators

**1. Data Collection Efficiency**
- **Metric:** Time saved on manual data entry
- **Target:** 95% reduction (from 40+ hours/month to <2 hours/month)
- **Measurement:** Track manual intervention time vs automated processing time

**2. Data Accuracy**
- **Metric:** Accuracy rate for P0 fields (name, price, variants, status)
- **Target:** 95%+ accuracy
- **Measurement:** Manual review of sample products, error tracking

**3. System Reliability**
- **Metric:** Error rate per scraping run
- **Target:** <5% error rate
- **Measurement:** Error tracking in dashboard, failed product count

**4. Coverage**
- **Metric:** Percentage of roasters successfully processed
- **Target:** 100% of active roasters
- **Measurement:** Run statistics, roaster success rates

**5. Performance**
- **Metric:** Full cadence completion time
- **Target:** <24 hours for 120-150 roasters
- **Measurement:** Run duration tracking, performance metrics

**6. Cost Efficiency**
- **Metric:** LLM cost per product
- **Target:** <$0.01 per product (with caching)
- **Measurement:** LLM API usage tracking, cost analysis

---

## MVP Scope

### Core Features

**Phase 1: Foundation (Weeks 1-2)**
- Platform adapters for Shopify and WooCommerce
- Basic API product discovery
- Database integration with Supabase RPC functions
- Data normalizers (weight, grind, price)

**Phase 2: HTML Verification (Weeks 2-3)**
- Crawl4ai integration for HTML scraping
- Product availability verification
- HTML artifact storage
- Coffee product classification (filter non-coffee items)

**Phase 3: LLM Extraction (Weeks 3-4)**
- DeepSeek LLM integration
- P0 field extraction (roast level, process, bean species)
- LLM caching to reduce costs
- Enrichment storage

**Phase 4: Data Pipeline (Weeks 4-5)**
- Complete data normalization
- Data validation layer
- RPC function calls for all data operations
- Variant extraction logic

**Phase 5: Orchestration (Weeks 5-6)**
- Scraping orchestrator
- APScheduler for monthly/weekly cadences
- Roaster queue manager
- Concurrency control

**Phase 6: Monitoring (Weeks 6-7)**
- Streamlit dashboard
- Overview metrics
- Run history and details
- Error tracking and alerts
- Manual trigger functionality

**Phase 7: Testing & Optimization (Weeks 7-8)**
- Testing with sample roasters
- Performance optimization
- Error handling refinement
- Documentation completion

### Out of Scope for MVP

- Other e-commerce platforms (Magento, BigCommerce, etc.)
- Authentication-required APIs
- Real-time scraping (only scheduled cadences)
- Mobile app for monitoring
- Multi-language support (English only)
- Product image download/storage (URLs only)
- Customer reviews scraping
- Inventory forecasting
- Competitive pricing analysis (data collection only)

### MVP Success Criteria

**Technical Success:**
- ✅ Can discover products from Shopify/WooCommerce APIs
- ✅ Can classify products as coffee vs non-coffee with 98%+ accuracy
- ✅ Can filter out non-coffee products (merchandise, gift hampers, accessories)
- ✅ Can verify product availability via HTML scraping
- ✅ Can extract P0 fields (name, price, variants, status) with 95%+ accuracy
- ✅ Can store data in Supabase database
- ✅ Can run manual scraping runs
- ✅ Basic dashboard shows runs and errors

**Business Success:**
- ✅ System processes 120-150 roasters automatically
- ✅ Manual data entry time reduced by 95%
- ✅ Data accuracy of 95%+ for P0 fields
- ✅ Weekly price monitoring operational
- ✅ Error rate <5% per run

### Future Vision

**v5+ Enhancements:**
- Additional platform support (Magento, custom APIs)
- Real-time webhook-based updates
- Advanced analytics and reporting
- Machine learning for data quality improvement
- Automated anomaly detection
- Multi-language support
- Customer reviews scraping
- Inventory forecasting
- Competitive pricing analysis

---

## Market Context

**Market Opportunity:**
- Indian specialty coffee market is growing rapidly
- 120-150 specialty coffee roasters identified
- Directory serves as critical resource for coffee enthusiasts
- Need for accurate, up-to-date product information

**Competitive Landscape:**
- Generic scraping tools lack coffee-specific intelligence
- Manual processes are not scalable
- Custom solutions are expensive and difficult to maintain

**Market Position:**
- First-mover advantage in automated coffee directory data collection
- Coffee-specific intelligence provides competitive differentiation
- Scalable architecture enables growth

---

## Financial Considerations

**Cost Structure:**
- **Infrastructure:** Minimal (Python script + Supabase)
- **LLM Costs:** <$0.01 per product (with caching)
- **Storage:** HTML artifacts retained for 1 month only
- **Development:** One-time development cost (8-week timeline)

**ROI:**
- **Time Savings:** 40+ hours/month → <2 hours/month (95% reduction)
- **Accuracy Improvement:** Reduces errors and manual corrections
- **Scalability:** Enables growth without proportional cost increase
- **Competitive Intelligence:** Weekly price monitoring enables market insights

**Cost Optimization:**
- LLM caching reduces duplicate API calls
- Incremental updates only process changed products
- Batch processing optimizes API usage
- Selective extraction (P0/P1 fields prioritized)

---

## Technical Preferences

**Technology Stack:**
- **Language:** Python 3.11+
- **Database:** Supabase (PostgreSQL)
- **LLM Provider:** DeepSeek API
- **HTML Scraping:** Crawl4ai
- **Scheduler:** APScheduler
- **Monitoring:** Streamlit
- **Notifications:** Slack Webhook

**Architecture Principles:**
- Modular design with platform adapters
- Separation of concerns
- Async/await support for concurrency
- Configuration-driven approach
- Comprehensive error handling

**Technical Constraints:**
- Public APIs only (no authentication required)
- Rate limiting must respect platform limits
- HTML artifacts retained for 1 month only
- LLM costs must be kept reasonable

---

## Organizational Context

**Project Type:** Greenfield project (no existing codebase)

**Current State:**
- Comprehensive technical specifications exist
- Database schema designed and migrated
- RPC functions created and tested
- Sample API responses available for testing

**Team Structure:**
- Data Team: Primary users, need accurate data
- Operations Team: System monitoring and maintenance
- Product Team: Quality assurance and manual corrections
- Development Team: Implementation and maintenance

**Stakeholders:**
- Product Owner: Strategic direction and priorities
- Technical Lead: Architecture and technical decisions
- Data Team: Data quality and accuracy requirements
- Operations Team: Monitoring and operational requirements

---

## Risks and Assumptions

### Key Risks

**1. LLM Extraction Accuracy**
- **Risk:** LLM may not accurately extract product attributes
- **Mitigation:** Start with P0 fields only, iterate on prompts, use caching, manual override available

**2. Platform API Changes**
- **Risk:** Shopify/WooCommerce APIs may change, breaking adapters
- **Mitigation:** Version adapters, monitor for breaking changes, test regularly

**3. Rate Limiting Issues**
- **Risk:** Platform rate limits may cause scraping failures
- **Mitigation:** Implement delays, respect robots.txt, monitor rate limits

**4. HTML Structure Variations**
- **Risk:** Different HTML structures across roasters may break extraction
- **Mitigation:** Robust HTML parsing, LLM extraction for edge cases, manual corrections

**5. Cost Overruns**
- **Risk:** LLM costs may exceed budget
- **Mitigation:** LLM caching, batch processing, monitor costs closely

**6. Incorrect Coffee Classification**
- **Risk:** System may incorrectly classify products as coffee/non-coffee
- **Mitigation:** LLM prompt engineering, manual override in dashboard, track classification accuracy

### Key Assumptions

- Roasters use standard Shopify/WooCommerce product structures
- Product pages are publicly accessible (no login required)
- HTML structure is relatively consistent across roasters
- LLM extraction accuracy improves with prompt engineering
- Database schema is stable (no major changes during v4)
- Supabase RPC functions handle concurrency correctly
- Roaster websites sell both coffee products and non-coffee items (merchandise, gift hampers, accessories) - system must filter these out
- LLM classification can accurately distinguish coffee from non-coffee products (98%+ accuracy expected)

---

## Timeline

**Development Timeline:** 8 weeks (7 phases)

**Phase Breakdown:**
- **Phase 1:** Foundation (Weeks 1-2)
- **Phase 2:** HTML Verification (Weeks 2-3)
- **Phase 3:** LLM Extraction (Weeks 3-4)
- **Phase 4:** Data Pipeline (Weeks 4-5)
- **Phase 5:** Orchestration (Weeks 5-6)
- **Phase 6:** Monitoring (Weeks 6-7)
- **Phase 7:** Testing & Optimization (Weeks 7-8)

**Milestones:**
- **Week 2:** Platform adapters and database integration complete
- **Week 3:** HTML scraping and classification operational
- **Week 4:** LLM extraction working for P0 fields
- **Week 5:** Complete data pipeline operational
- **Week 6:** Orchestration and scheduling functional
- **Week 7:** Dashboard operational
- **Week 8:** System tested and optimized, ready for production

**Go-Live Criteria:**
- All MVP features complete
- Testing with 5-10 sample roasters successful
- Error rate <5%
- Data accuracy 95%+
- Dashboard operational
- Documentation complete

---

## Supporting Materials

**Related Documents:**
- **PRD:** `docs/prd.md` - Detailed product requirements document
- **Technical Specifications:** `docs/sprint-artifacts/technical-specifications.md` - Technical implementation details
- **Scraping System Analysis:** `docs/sprint-artifacts/scraping-system-analysis.md` - System analysis
- **API Structure Analysis:** `docs/sprint-artifacts/api-structure-analysis.md` - API analysis
- **Database Schema Review:** `docs/sprint-artifacts/database-schema-review.md` - Database design
- **Fresh Start Assessment:** `docs/sprint-artifacts/fresh-start-assessment.md` - Project assessment

**Database Schema:**
- **Schema Types:** `docs/supabase.ts` - Generated TypeScript types
- **Tables:** `docs/db/tables.md` - Table documentation
- **RPC Functions:** `docs/db/rpc.md` - RPC function documentation
- **Migrations:** `docs/db/migrations/` - Database migrations

**Sample Data:**
- **Shopify Samples:** `samples/shopify/` - Sample Shopify API responses
- **WooCommerce Samples:** `samples/woocommerce/` - Sample WooCommerce API responses

---

_This Product Brief captures the vision and requirements for ICB Scraping System v4._

_It was created through collaborative discovery and reflects the unique needs of this greenfield project._

_Next: Architecture workflow will transform this brief and PRD into detailed technical architecture document._

