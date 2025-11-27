# Epic 3 Extraction - Verified Implementation Guide

**Date:** 2025-01-XX  
**Author:** Bob (Scrum Master)  
**Status:** Verified with Crawl4ai Documentation (Context7)

---

## Verification Summary

✅ **Verified with Crawl4ai Documentation:**
- `LLMExtractionStrategy` usage confirmed
- `LLMConfig` structure confirmed
- `input_format="markdown"` supported and token-efficient
- `result.extracted_content` is JSON string (needs parsing)
- Can combine with existing `CrawlerRunConfig` settings
- Schema can use `model_json_schema()` (Pydantic v2) or `schema()` (Pydantic v1)

---

## Implementation: Epic 2 Story 2.1 Update

### Step 1: Add Imports

```python
# In src/scrapers/crawl4ai_client.py
from crawl4ai import LLMExtractionStrategy, LLMConfig
from pydantic import BaseModel, Field
from typing import Optional, List
import json
import os
```

### Step 2: Define Pydantic Schemas

```python
# In src/scrapers/crawl4ai_client.py or separate schemas module

class P0Fields(BaseModel):
    """P0 fields: Critical product attributes."""
    roast_level: Optional[str] = Field(None, description="Roast level enum value")
    process: Optional[str] = Field(None, description="Process enum value")
    bean_species: Optional[str] = Field(None, description="Bean species enum value")
    confidence: float = Field(0.0, description="Confidence score 0.0-1.0")

class P1Fields(BaseModel):
    """P1 fields: Important product attributes."""
    flavor_notes: Optional[List[str]] = Field(None, description="List of flavor notes")
    regions: Optional[List[str]] = Field(None, description="List of regions")
    tags: Optional[List[str]] = Field(None, description="List of tags")
    roast_style: Optional[str] = Field(None, description="Additional roast info")
    confidence: float = Field(0.0, description="Confidence score 0.0-1.0")

class P2Fields(BaseModel):
    """P2 fields: Optional product attributes."""
    crop_year: Optional[int] = Field(None, description="Crop year")
    sensory_params: Optional[dict] = Field(None, description="Sensory parameters")
    brew_methods: Optional[List[str]] = Field(None, description="Recommended brew methods")
    confidence: float = Field(0.0, description="Confidence score 0.0-1.0")
```

### Step 3: Update `fetch_html()` Method

**Location:** `src/scrapers/crawl4ai_client.py`, in `_fetch_with_retry()` function

**Add extraction strategy to existing `CrawlerRunConfig`:**

```python
async def _fetch_with_retry():
    try:
        # ... existing markdown_generator setup ...
        
        # Create P0 extraction strategy
        p0_extraction = LLMExtractionStrategy(
            llm_config=LLMConfig(
                provider="deepseek/deepseek-chat",
                api_token=os.getenv("DEEPSEEK_API_KEY")
            ),
            schema=P0Fields.model_json_schema(),  # Pydantic v2
            extraction_type="schema",
            instruction="""Extract P0 fields (roast_level, process, bean_species) from the product page content.
            Return None for fields that cannot be determined from the content.
            Validate enum values: roast_level must be one of [light, light_medium, medium, medium_dark, dark].
            Process must be one of [washed, natural, honey, anaerobic, etc.].
            Bean species must be one of [arabica, robusta, liberica, blend].""",
            input_format="markdown",  # Use markdown (token-efficient, already generated)
            extra_args={
                "temperature": 0.0,  # Deterministic output
                "max_tokens": 500
            }
        )
        
        # Configure crawler run settings (ADD extraction_strategy)
        run_config = CrawlerRunConfig(
            # ... existing config ...
            page_timeout=30000,
            wait_until="networkidle",
            delay_before_return_html=0.5,
            excluded_tags=['script', 'style', 'nav', 'footer', 'header'],
            markdown_generator=markdown_generator,
            extraction_strategy=p0_extraction,  # NEW: Add extraction strategy
        )
        
        # Fetch HTML using AsyncWebCrawler
        result = await self.crawler.arun(url=url, config=run_config)
        
        # ... existing HTML/markdown extraction ...
        
        # NEW: Parse extracted content
        extracted_p0 = None
        if result.success and result.extracted_content:
            try:
                extracted_data = json.loads(result.extracted_content)
                extracted_p0 = extracted_data  # Contains P0Fields structure
                logger.info(
                    "Extracted P0 fields from Crawl4ai",
                    extra={
                        "url": url,
                        "roast_level": extracted_p0.get("roast_level"),
                        "process": extracted_p0.get("process"),
                        "bean_species": extracted_p0.get("bean_species"),
                        "confidence": extracted_p0.get("confidence", 0.0),
                    }
                )
            except json.JSONDecodeError as e:
                logger.warning(
                    "Failed to parse extracted content",
                    extra={"url": url, "error": str(e), "content": result.extracted_content[:200]}
                )
        
        # Return in response dict (ADD extracted_p0)
        return {
            "html": html,
            "cleaned_html": cleaned_html,
            "markdown": markdown,
            "status_code": status_code,
            "success": success,
            "error": error_message,
            "extracted_p0": extracted_p0,  # NEW: Add extracted data
        }
```

### Step 4: Store Extracted Data in Enrichments Table

**After `fetch_html()` returns, store in enrichments:**

```python
# In orchestrator or wherever fetch_html() is called
result = await crawl4ai_client.fetch_html(url, ...)

if result["success"] and result.get("extracted_p0"):
    # Store in enrichments table
    enrichment_data = {
        "artifact_id": artifact_id,  # From scrape_artifacts table
        "field": "p0_fields",
        "llm_result": result["extracted_p0"],
        "confidence_score": result["extracted_p0"].get("confidence", 0.0),
        "applied": False,  # Will be applied in Epic 3 Story 3.4
    }
    # Use Supabase client to insert
    # client.table("enrichments").insert(enrichment_data).execute()
```

---

## Implementation: Epic 3 Stories (Fallback)

### Story 3.1: P0 Fields Fallback

**Pattern:** Check extracted data, fill gaps with direct LLM call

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
        p0_data = existing_extraction.get("p0_fields") or existing_extraction
        # Check which fields are missing
        missing_fields = [
            field for field in ["roast_level", "process", "bean_species"]
            if not p0_data.get(field)
        ]
        
        if not missing_fields:
            # All fields present, return existing
            logger.info("All P0 fields already extracted", extra={"artifact_id": artifact_id})
            return p0_data
    
    # Use direct LLM call to extract (or fill gaps)
    # Use existing extract_p0_fields() from llm_extractor.py
    # But only extract missing fields if existing_extraction provided
    # ... existing LLM extraction logic ...
```

---

## Key Verification Points

✅ **LLMExtractionStrategy:**
- Uses `llm_config=LLMConfig(provider="...", api_token="...")`
- Schema: `model_json_schema()` (Pydantic v2) or `schema()` (Pydantic v1)
- `extraction_type="schema"` for Pydantic schemas
- `input_format="markdown"` supported (token-efficient)
- `instruction` provides extraction guidance

✅ **CrawlerRunConfig:**
- `extraction_strategy` parameter accepts `LLMExtractionStrategy`
- Can combine with existing config (markdown_generator, excluded_tags, etc.)
- Extraction happens during `arun()` call

✅ **Result:**
- `result.extracted_content` is JSON string (needs `json.loads()`)
- `result.success` indicates crawl success
- `result.markdown` still available (MarkdownGenerationResult)

✅ **Input Format:**
- `input_format="markdown"` uses generated markdown (token-efficient)
- Alternative: `input_format="html"` or `input_format="fit_markdown"`

---

## Decision: Separate vs Combined Extraction

**Option A: Extract P0/P1/P2 Separately (3 calls)**
- Pros: Focused extraction, smaller schemas, easier debugging
- Cons: 3 LLM calls per product (higher cost)

**Option B: Extract All Fields Combined (1 call)**
- Pros: Single LLM call, lower cost
- Cons: Larger schema, more complex instruction

**Recommendation:** Start with **Option A (P0 only)** in Epic 2 Story 2.1, then add P1/P2 in Epic 3 if needed. This allows:
- Incremental implementation
- Better error handling per field group
- Easier to optimize each extraction separately

---

## Next Steps

1. ✅ **Verified:** Implementation approach confirmed with Crawl4ai docs
2. **Update Epic 2 Story 2.1:** Add P0 extraction strategy
3. **Test:** Verify extraction works with sample products
4. **Update Epic 3 Stories:** Implement fallback logic
5. **Monitor:** Track extraction success rate and costs

---

*Status: Verified and Ready for Implementation*

