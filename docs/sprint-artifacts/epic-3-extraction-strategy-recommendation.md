# Epic 3 Extraction Strategy Recommendation

**Date:** 2025-01-XX  
**Author:** Bob (Scrum Master)  
**Context:** Sprint Planning - Epic 3 Preparation  
**Updated:** Based on Crawl4ai extraction capabilities review

---

## Executive Summary

**Selected Strategy:** Use Crawl4ai's `LLMExtractionStrategy` during HTML fetch (Epic 2) as primary extraction method, with direct LLM calls as fallback to fill any missing fields.

**Approach:**
- **Primary:** Extract P0/P1/P2 fields during HTML fetch using Crawl4ai's built-in extraction
- **Fallback:** Use direct LLM calls (Epic 3) to fill gaps for any missing fields
- Leverages Crawl4ai's native LLM extraction features (efficient)
- Direct LLM fallback ensures completeness (cost-effective)
- Best of both worlds: efficiency + completeness

**Benefits:**
- Primary extraction happens during fetch (single operation, efficient)
- Fallback only for missing fields (cost-effective, targeted)
- Uses markdown content (token-efficient, already generated)
- Maintains 95%+ accuracy for P0 fields
- Simpler architecture than separate extraction pipeline

---

## Key Insights

### API Description = Website Content

**Critical Finding:** The API description (`body_html`/`short_description`) contains the **same content** as what's displayed on the website. Therefore:
- ✅ No need to include API description separately in LLM prompt
- ✅ HTML content from Crawl4ai already contains all necessary information
- ✅ Single source of truth: HTML content from the website

### Crawl4ai Built-in Extraction

**Discovery:** Crawl4ai provides `LLMExtractionStrategy` that can extract structured data **during the HTML fetch**:
- Uses Pydantic schemas for structured output
- Supports multiple LLM providers (OpenAI, DeepSeek, Ollama, etc.)
- Can extract directly from markdown/HTML during crawl
- Returns structured JSON in `result.extracted_content`
- Supports chunking for large pages
- Includes token usage tracking

**Current Implementation:** Epic 2 Story 2.1 already uses Crawl4ai to fetch HTML and generate markdown, but doesn't use extraction strategy yet.

---

## Strategy Options

### Option 1: Crawl4ai LLM Extraction During Fetch (RECOMMENDED)
**Approach:** Use Crawl4ai's `LLMExtractionStrategy` during HTML fetch (Epic 2) to extract structured data directly.

**Implementation:**
- Add `LLMExtractionStrategy` to `CrawlerRunConfig` in `Crawl4aiClient.fetch_html()`
- Define Pydantic schemas for P0/P1/P2 fields
- Configure DeepSeek LLM provider (already using for classification)
- Extract structured data during crawl, store in `result.extracted_content`
- Store extracted data in `enrichments` table after fetch

**Pros:**
- ✅ Single-step process (fetch + extract in one operation)
- ✅ Leverages Crawl4ai's native capabilities
- ✅ Uses markdown content (already optimized for LLM)
- ✅ Built-in chunking for large pages
- ✅ Token usage tracking included
- ✅ Simpler architecture (no separate extraction step)
- ✅ Consistent with existing Crawl4ai integration

**Cons:**
- ⚠️ Requires updating Epic 2 Story 2.1 (add extraction strategy)
- ⚠️ Slightly longer fetch time (extraction happens during fetch)

**Cost Estimate:** ~$0.01 per product (same as separate extraction, with caching)

---

### Option 2: Separate LLM Extraction After Fetch (Current Plan)
**Approach:** Extract P0/P1/P2 fields using separate LLM extraction step after HTML fetch (Epic 3).

**Pros:**
- ✅ Separates concerns (fetch vs. extract)
- ✅ Already planned in Epic 3 stories
- ✅ Can retry extraction without re-fetching HTML

**Cons:**
- ❌ Two-step process (fetch, then extract)
- ❌ Doesn't leverage Crawl4ai's built-in extraction
- ❌ More complex architecture
- ❌ Need to store HTML, then process it again

**Cost Estimate:** ~$0.01 per product (with caching)

---

### Option 3: Pattern Matching + LLM Fallback (Not Recommended)
**Approach:** Try to extract from API description using pattern matching, then use LLM for missing fields.

**Pros:**
- ✅ Potentially lower LLM costs (skip LLM if pattern matching succeeds)

**Cons:**
- ❌ Complex implementation (two extraction methods)
- ❌ Pattern matching is error-prone (miss variations, false positives)
- ❌ Platform-specific logic needed
- ❌ Incomplete coverage (API data often missing P0/P1/P2 fields)
- ❌ Maintenance burden (patterns need constant updates)
- ❌ Lower accuracy than LLM
- ❌ API description = website content (no unique value)

**Cost Estimate:** ~$0.005-0.01 per product (varies by success rate)

**Verdict:** Not recommended - complexity not worth minimal cost savings

---

## Recommendation: Option 1 - Crawl4ai LLM Extraction During Fetch

### Rationale

1. **Leverages Existing Infrastructure:**
   - Crawl4ai already integrated in Epic 2
   - Markdown generation already optimized for LLM
   - DeepSeek LLM already configured for classification
   - Natural extension of current architecture

2. **Simpler Architecture:**
   - Single-step process (fetch + extract)
   - No separate extraction pipeline needed
   - Fewer moving parts = easier maintenance
   - Extraction happens when content is fresh in memory

3. **Better Performance:**
   - No need to store HTML, then re-process it
   - Extraction happens during fetch (one operation)
   - Markdown already generated (optimized for LLM)
   - Built-in chunking for large pages

4. **Cost Efficiency:**
   - Same cost as separate extraction (~$0.01 per product)
   - Uses markdown (40-60% token reduction vs. HTML)
   - Built-in caching support
   - Token usage tracking included

5. **Accuracy:**
   - Uses Pydantic schemas for structured output
   - LLM understands context and variations
   - 95%+ accuracy for P0 fields (same as separate extraction)

### Implementation Details

**Update Epic 2 Story 2.1:**
```python
from crawl4ai import LLMExtractionStrategy, LLMConfig
from pydantic import BaseModel, Field

class P0Fields(BaseModel):
    roast_level: Optional[str] = Field(None, description="Roast level enum value")
    process: Optional[str] = Field(None, description="Process enum value")
    bean_species: Optional[str] = Field(None, description="Bean species enum value")
    confidence: float = Field(0.0, description="Confidence score 0.0-1.0")

# In Crawl4aiClient.fetch_html():
extraction_strategy = LLMExtractionStrategy(
    llm_config=LLMConfig(
        provider="deepseek/deepseek-chat",
        api_token=os.getenv("DEEPSEEK_API_KEY")
    ),
    schema=P0Fields.model_json_schema(),
    extraction_type="schema",
    instruction="Extract P0 fields (roast_level, process, bean_species) from the product page content.",
    input_format="markdown",  # Use markdown (already optimized)
    extra_args={"temperature": 0.0, "max_tokens": 500}
)

run_config = CrawlerRunConfig(
    # ... existing config ...
    extraction_strategy=extraction_strategy
)

result = await self.crawler.arun(url=url, config=run_config)

# Access extracted data
if result.extracted_content:
    extracted_data = json.loads(result.extracted_content)
    # Store in enrichments table
```

**Benefits:**
- Extraction happens during fetch (single operation)
- Uses markdown (token-efficient)
- Structured output via Pydantic schema
- Can extract P0, P1, P2 in separate calls or combined

---

## Cost Analysis

### Scenario: 120 roasters, ~1500 products total

**Option 1 (Crawl4ai extraction during fetch - RECOMMENDED):**
- Cost per product: ~$0.01 (uses markdown, token-efficient)
- Total cost: ~$15 (with 50% cache hit rate: ~$7.50)
- **Note:** Same cost as separate extraction, but simpler architecture

**Option 2 (Separate extraction after fetch):**
- Cost per product: ~$0.01
- Total cost: ~$15 (with 50% cache hit rate: ~$7.50)
- **Note:** Same cost, but more complex (two-step process)

**Option 3 (Pattern matching + LLM fallback):**
- Pattern matching success: ~40% (estimated)
- LLM fallback: 60% of products
- Cost: ~$0.005 (pattern) + $0.01 (LLM) × 0.6 = ~$0.011 per product
- Total cost: ~$16.50 (with caching: ~$8.25)
- **Note:** More complex, lower accuracy, minimal cost savings

**Conclusion:** Option 1 (Crawl4ai extraction) provides best balance of simplicity, accuracy, and cost. Same cost as Option 2, but simpler architecture.

---

## Implementation Plan

### Epic 2 Story 2.1: Add Crawl4ai Extraction Strategy

**Update `Crawl4aiClient.fetch_html()`:**

1. **Add Pydantic Schemas:**
   ```python
   from pydantic import BaseModel, Field
   from typing import Optional, List
   
   class P0Fields(BaseModel):
       roast_level: Optional[str] = Field(None, description="Roast level enum value")
       process: Optional[str] = Field(None, description="Process enum value")
       bean_species: Optional[str] = Field(None, description="Bean species enum value")
       confidence: float = Field(0.0, description="Confidence score 0.0-1.0")
   
   class P1Fields(BaseModel):
       flavor_notes: Optional[List[str]] = Field(None, description="List of flavor notes")
       regions: Optional[List[str]] = Field(None, description="List of regions")
       tags: Optional[List[str]] = Field(None, description="List of tags")
       roast_style: Optional[str] = Field(None, description="Additional roast info")
       confidence: float = Field(0.0, description="Confidence score 0.0-1.0")
   
   class P2Fields(BaseModel):
       crop_year: Optional[int] = Field(None, description="Crop year")
       sensory_params: Optional[dict] = Field(None, description="Sensory parameters")
       brew_methods: Optional[List[str]] = Field(None, description="Recommended brew methods")
       confidence: float = Field(0.0, description="Confidence score 0.0-1.0")
   ```

2. **Add Extraction Strategy to CrawlerRunConfig:**
   ```python
   from crawl4ai import LLMExtractionStrategy, LLMConfig
   
   # Extract P0 fields during fetch
   p0_extraction = LLMExtractionStrategy(
       llm_config=LLMConfig(
           provider="deepseek/deepseek-chat",
           api_token=os.getenv("DEEPSEEK_API_KEY")
       ),
       schema=P0Fields.model_json_schema(),
       extraction_type="schema",
       instruction="Extract P0 fields (roast_level, process, bean_species) from the product page. Return None for fields that cannot be determined.",
       input_format="markdown",  # Use markdown (token-efficient)
       extra_args={"temperature": 0.0, "max_tokens": 500}
   )
   
   run_config = CrawlerRunConfig(
       # ... existing config ...
       extraction_strategy=p0_extraction  # Can extract P0, P1, P2 separately or combined
   )
   ```

3. **Extract and Return Data:**
   ```python
   result = await self.crawler.arun(url=url, config=run_config)
   
   # Parse extracted content
   extracted_data = {}
   if result.extracted_content:
       try:
           extracted_data = json.loads(result.extracted_content)
       except json.JSONDecodeError:
           logger.warning("Failed to parse extracted content", extra={"url": url})
   
   # Return in response dict
   return {
       "html": result.html or "",
       "cleaned_html": result.cleaned_html or "",
       "markdown": markdown,
       "status_code": status_code,
       "success": success,
       "error": error_message,
       "extracted_p0": extracted_data.get("p0_fields"),  # New field
       "extracted_p1": extracted_data.get("p1_fields"),  # New field
       "extracted_p2": extracted_data.get("p2_fields"),  # New field
   }
   ```

4. **Store Extracted Data:**
   - Store in `enrichments` table after fetch
   - Link to `artifact_id` from `scrape_artifacts`
   - Mark as `applied=False` initially

### Epic 3 Stories: Fallback for Missing Fields

**Story 3.1: LLM Extraction for P0 Fields (Fallback)**
- Check if P0 fields extracted from Crawl4ai
- If any P0 field is missing (None), use direct LLM call to fill gaps
- Use markdown content from Epic 2 (already stored)
- Store additional enrichments for missing fields
- Cache key: `md5(f"{markdown[:2000]}{name}{description[:500]}".encode())`

**Story 3.2: LLM Extraction for P1 Fields (Fallback)**
- Same approach: Check extracted data, fill gaps with direct LLM

**Story 3.3: LLM Extraction for P2 Fields (Fallback)**
- Same approach: Check extracted data, fill gaps with direct LLM

**Story 3.4: Apply Enrichments**
- Same as planned: Apply all enrichments (from Crawl4ai + direct LLM) to coffee records

**Implementation Pattern:**
```python
async def extract_p0_fields_fallback(
    markdown: str,
    product_name: str,
    product_description: str,
    artifact_id: str,
    existing_extraction: Optional[Dict] = None
) -> Dict:
    """Extract P0 fields, using existing extraction if available."""
    
    # Check if we already have extraction from Crawl4ai
    if existing_extraction:
        p0_data = existing_extraction.get("p0_fields", {})
        # Only extract missing fields
        missing_fields = [
            field for field in ["roast_level", "process", "bean_species"]
            if not p0_data.get(field)
        ]
        
        if not missing_fields:
            # All fields present, return existing
            return p0_data
    
    # Use direct LLM call to extract (or fill gaps)
    # ... existing LLM extraction logic ...
```

**Benefits:**
- Primary extraction during fetch (efficient, uses Crawl4ai)
- Fallback only for missing fields (cost-effective)
- Best of both worlds: efficiency + completeness

---

## Alternative Consideration: Lightweight API Pre-Extraction

If cost is a major concern, we could add a **lightweight pre-extraction step** that:
- Uses simple keyword matching on API description
- Only extracts obvious cases (e.g., "Dark Roast" → roast_level="dark")
- Falls back to LLM for everything else
- **BUT:** This adds complexity for minimal cost savings

**Recommendation:** Skip this. The cost savings (~$2-4 per run) don't justify the added complexity and maintenance burden.

---

## Decision

**Selected Strategy:** **Option 1 - Crawl4ai LLM Extraction During Fetch with Direct LLM Fallback**

- **Primary:** Use Crawl4ai's `LLMExtractionStrategy` during HTML fetch (Epic 2)
- **Fallback:** Direct LLM call to fill gaps for any missing fields
- Single-step primary extraction (fetch + extract in one operation)
- Leverages existing Crawl4ai integration
- Uses markdown content (token-efficient)
- Best accuracy (95%+ for P0 fields)
- Cost-effective: Only use direct LLM for missing fields

**Implementation Flow:**
1. **Epic 2 Story 2.1:** Add `LLMExtractionStrategy` to fetch_html() - extract P0/P1/P2 during fetch
2. **Epic 3 Story 3.1-3.3:** Check extracted data, use direct LLM call to fill any missing fields
3. **Epic 3 Story 3.4:** Apply enrichments (same as planned)

**Benefits:**
- Primary extraction happens during fetch (efficient)
- Fallback only for missing fields (cost-effective)
- Best of both worlds: Crawl4ai efficiency + direct LLM flexibility

---

*Generated: 2025-01-XX*  
*Analysis Type: Technical Strategy Recommendation*  
*Status: Ready for Review*

