# ICB Scraping System - Analysis & Specifications

**Analyst:** BMAD BMM Agent  
**Date:** 2024-12-19  
**Status:** Fresh Start Initiated - Ready for Implementation

---

## 📋 Document Index

This folder contains comprehensive analysis and technical specifications for the Indian Specialty Coffee Directory scraping system.

### Core Documents

1. **[fresh-start-assessment.md](./fresh-start-assessment.md)** ⭐ NEW
   - Current state analysis (greenfield project)
   - Implementation readiness assessment
   - Fresh start plan with 7 phases
   - Immediate next steps
   - Risk assessment and success criteria

2. **[scraping-system-analysis.md](./scraping-system-analysis.md)**
   - Product datapoints extraction matrix (50+ fields)
   - Scraping workflow architecture
   - Data extraction pipeline specifications
   - Streamlit dashboard requirements
   - Implementation roadmap (7 phases, 8 weeks)

3. **[api-structure-analysis.md](./api-structure-analysis.md)**
   - Shopify API structure analysis (based on real samples)
   - WooCommerce API structure analysis (based on real samples)
   - Data mapping specifications
   - Extraction challenges & solutions
   - Rate limiting considerations

4. **[technical-specifications.md](./technical-specifications.md)**
   - Complete code structure and architecture
   - Platform adapter implementations (Shopify, WooCommerce)
   - DeepSeek LLM integration
   - Crawl4ai integration
   - APScheduler implementation
   - Slack notifications
   - Streamlit dashboard code
   - Configuration files

---

## 🎯 Key Decisions Made

| Decision | Choice | Notes |
|----------|--------|-------|
| **LLM Provider** | DeepSeek | Cost-effective, good performance |
| **HTML Scraping** | Crawl4ai | Primary tool, no fallback needed |
| **Task Queue** | Simple Scheduler | APScheduler, no Celery/BullMQ |
| **Notifications** | Slack | Webhook-based alerts |
| **Data Retention** | 1 Month | HTML artifacts stored locally |
| **Manual Corrections** | Yes | Streamlit dashboard allows edits |
| **API Auth** | Public APIs | No authentication required |

---

## 📊 System Overview

### Architecture Flow

```
Public API Endpoints (Shopify/WooCommerce)
    ↓
Product Discovery (API JSON)
    ↓
HTML Page Verification (Crawl4ai)
    ↓
LLM Extraction (DeepSeek) - Unstructured Data
    ↓
Data Normalization (Weight, Grind, Price)
    ↓
Database Upsert (Supabase RPC Functions)
    ↓
Monitoring & Alerts (Streamlit + Slack)
```

### Key Components

1. **Platform Adapters** (`src/adapters/`)
   - `ShopifyAdapter`: Parses `/products.json`
   - `WooCommerceAdapter`: Parses `/wp-json/wc/v3/products`

2. **Extractors** (`src/extractors/`)
   - `LLMExtractor`: DeepSeek integration for unstructured data
   - `HTMLParser`: HTML parsing utilities
   - `Normalizers`: Weight, grind, price normalization

3. **Scrapers** (`src/scrapers/`)
   - `Crawl4aiClient`: HTML fetching
   - `HTMLVerifier`: Product availability verification

4. **Orchestrator** (`src/orchestrator/`)
   - `ScrapingOrchestrator`: Main orchestration logic
   - `RunManager`: Run lifecycle management

5. **Scheduler** (`src/scheduler/`)
   - `ScraperScheduler`: APScheduler setup
   - Monthly full cadence, weekly price cadence

6. **Dashboard** (`dashboard/`)
   - Streamlit app with 6 pages
   - Manual correction capabilities

---

## 🔍 Product Datapoints Extraction

### Priority Levels

- **P0 (Critical):** Product name, slug, description, status, variants (weight, grind, price, stock)
- **P1 (Important):** Roast level, process, species, tags, geographic data
- **P2 (Optional):** Sensory params, flavor notes, brew methods, crop year

### Extraction Sources

| Datapoint | API Source | HTML Source | LLM Source |
|-----------|-----------|-------------|------------|
| Product Name | ✅ | ✅ | - |
| Variant Weight | ✅ (Shopify) | ✅ | ✅ |
| Variant Grind | ✅ (Shopify) | ✅ | ✅ |
| Variant Price | ✅ | ✅ | - |
| Roast Level | - | ✅ | ✅ |
| Process | - | ✅ | ✅ |
| Flavor Notes | - | ✅ | ✅ |
| Sensory Params | - | ✅ | ✅ |

---

## 📅 Cadence Schedule

### Full Cadence (Monthly)
- **When:** 1st of month, 2:00 AM
- **Scope:** All roasters, all products
- **Actions:**
  - Discover all products via API
  - Verify HTML pages
  - Extract all datapoints (LLM)
  - Upsert all data
  - Detect new/discontinued products

### Price Cadence (Weekly)
- **When:** Monday, 3:00 AM
- **Scope:** All roasters, existing products only
- **Actions:**
  - Fetch current prices via API
  - Compare with last known price
  - Insert price records if changed
  - Update variant prices
  - Trigger alerts if price delta > threshold

---

## 🛠️ Implementation Phases

### Phase 1: Foundation (Weeks 1-2)
- Project structure setup
- Platform adapters (Shopify, WooCommerce)
- Basic API product discovery
- Supabase connection

### Phase 2: HTML Verification (Weeks 2-3)
- Crawl4ai integration
- HTML page fetching
- Product availability verification
- Artifact storage

### Phase 3: LLM Extraction (Weeks 3-4)
- DeepSeek integration
- Extraction prompts
- LLM cache
- Enrichments storage

### Phase 4: Data Pipeline (Weeks 4-5)
- Unit conversion utilities
- Enum mapping functions
- Data validation
- RPC function calls

### Phase 5: Orchestration (Weeks 5-6)
- Scraping orchestrator
- Cadence scheduler
- Queue manager
- Concurrency control

### Phase 6: Monitoring (Weeks 6-7)
- Streamlit dashboard
- Overview metrics
- Runs history
- Error/warning logging
- Manual triggers

### Phase 7: Testing & Optimization (Weeks 7-8)
- Test with sample roasters
- Optimize LLM extraction
- Fine-tune error handling
- Performance testing
- Documentation

---

## 📦 Dependencies

```txt
# Core
python>=3.11
supabase>=2.0.0
requests>=2.31.0

# LLM
deepseek>=0.1.0  # Or appropriate DeepSeek SDK

# HTML Scraping
crawl4ai>=0.3.0
beautifulsoup4>=4.12.0

# Scheduler
apscheduler>=3.10.0

# Dashboard
streamlit>=1.28.0

# Utilities
python-dotenv>=1.0.0
pydantic>=2.0.0
```

---

## 🔐 Environment Variables

```bash
# Required
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
DEEPSEEK_API_KEY=your-deepseek-api-key

# Optional
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
LOG_LEVEL=INFO
```

---

## 📈 Success Metrics

- **Coverage:** 120-150 roasters successfully integrated
- **Data Completeness:** 80%+ products have all P0 fields
- **Accuracy:** 95%+ correct status detection
- **Performance:** Full cadence completes in <24 hours
- **Reliability:** <5% error rate per run

---

## 🚀 Quick Start

1. **Review Documents:**
   - Start with `scraping-system-analysis.md` for overview
   - Check `api-structure-analysis.md` for API details
   - Reference `technical-specifications.md` for implementation

2. **Set Up Environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # or `venv\Scripts\activate` on Windows
   pip install -r requirements.txt
   cp .env.example .env
   # Edit .env with your credentials
   ```

3. **Begin Implementation:**
   - Follow Phase 1 checklist in `technical-specifications.md`
   - Start with platform adapters
   - Test with sample API responses

---

## 📝 Notes

- All prices are in INR (no currency conversion needed)
- HTML artifacts stored locally for 1 month
- Manual corrections available via Streamlit dashboard
- Slack alerts for critical errors
- Simple scheduler (no complex queue system)

---

## 🔗 Related Documentation

- Database Schema: `../db/tables.md`
- Database ERD: `../db/erd.md`
- Database Enums: `../db/enums.md`
- Database RPC: `../db/rpc.md`

---

**Questions or Issues?** Refer to the detailed specifications in each document.

