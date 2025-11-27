# Epic 3 Extraction Implementation Summary

**Date:** 2025-01-XX  
**Author:** Bob (Scrum Master)  
**Status:** Approved Strategy

---

## Decision

**Selected Approach:** Crawl4ai LLM Extraction During Fetch + Direct LLM Fallback

- **Primary:** Extract during HTML fetch using Crawl4ai's `LLMExtractionStrategy`
- **Fallback:** Direct LLM calls to fill missing fields

---

## Implementation Overview

### Epic 2 Story 2.1: Add Extraction Strategy

**Changes to `Crawl4aiClient.fetch_html()`:**

1. **Add Pydantic Schemas** for P0/P1/P2 fields (in same file or separate module)
2. **Import LLMExtractionStrategy and LLMConfig** from crawl4ai
3. **Create extraction strategy** with DeepSeek LLM config
4. **Add `extraction_strategy`** to existing `CrawlerRunConfig`
5. **Parse `result.extracted_content`** (JSON string) after crawl
6. **Return extracted data** in response dict: `extracted_p0`, `extracted_p1`, `extracted_p2`
7. **Store in enrichments table** (mark as `applied=False`)

**Implementation Notes:**
- Can extract P0/P1/P2 separately (3 calls) or combined (1 call)
- Uses `input_format="markdown"` (token-efficient, already generated)
- `result.extracted_content` is JSON string, needs `json.loads()`
- Can combine with existing `markdown_generator` and other config
- Extraction happens during fetch (single operation)

**Output:** `fetch_html()` returns extracted P0/P1/P2 data in response dict

### Epic 3 Stories: Fallback for Missing Fields

**Story 3.1: P0 Fields Fallback**
- Check if P0 fields extracted from Crawl4ai
- If missing: Use direct LLM call to fill gaps
- Store additional enrichments

**Story 3.2: P1 Fields Fallback**
- Same pattern: Check extracted, fill gaps

**Story 3.3: P2 Fields Fallback**
- Same pattern: Check extracted, fill gaps

**Story 3.4: Apply Enrichments**
- Apply all enrichments (Crawl4ai + direct LLM) to coffee records

---

## Key Implementation Details (Verified with Crawl4ai Documentation)

### Pydantic Schemas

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
    sensory_params: Optional[dict] = Field(None, description="Sensory parameters dict")
    brew_methods: Optional[List[str]] = Field(None, description="Recommended brew methods")
    confidence: float = Field(0.0, description="Confidence score 0.0-1.0")
```

**Note:** Field descriptions help LLM understand what to extract.

### Extraction Strategy (Verified with Crawl4ai Docs)

```python
from crawl4ai import LLMExtractionStrategy, LLMConfig
import json

# Option 1: Extract P0 fields only (simpler, focused)
p0_extraction = LLMExtractionStrategy(
    llm_config=LLMConfig(
        provider="deepseek/deepseek-chat",  # Or "deepseek/deepseek-chat"
        api_token=os.getenv("DEEPSEEK_API_KEY")
    ),
    schema=P0Fields.model_json_schema(),  # Pydantic v2 (or .schema() for v1)
    extraction_type="schema",
    instruction="Extract P0 fields (roast_level, process, bean_species) from the product page. Return None for fields that cannot be determined.",
    input_format="markdown",  # Token-efficient (uses markdown already generated)
    extra_args={"temperature": 0.0, "max_tokens": 500}
)

# Option 2: Extract all fields in one call (more efficient, but larger schema)
class AllFields(BaseModel):
    p0: P0Fields
    p1: P1Fields
    p2: P2Fields

all_fields_extraction = LLMExtractionStrategy(
    llm_config=LLMConfig(
        provider="deepseek/deepseek-chat",
        api_token=os.getenv("DEEPSEEK_API_KEY")
    ),
    schema=AllFields.model_json_schema(),
    extraction_type="schema",
    instruction="Extract all product fields: P0 (roast_level, process, bean_species), P1 (flavor_notes, regions, tags), P2 (crop_year, sensory_params, brew_methods). Return None for unknown fields.",
    input_format="markdown",
    extra_args={"temperature": 0.0, "max_tokens": 1500}  # Larger for all fields
)

# Add to CrawlerRunConfig (can combine with existing config)
run_config = CrawlerRunConfig(
    # ... existing config (markdown_generator, excluded_tags, etc.) ...
    extraction_strategy=p0_extraction,  # Or all_fields_extraction
)

# After crawl, parse extracted content
result = await self.crawler.arun(url=url, config=run_config)

if result.success and result.extracted_content:
    try:
        extracted_data = json.loads(result.extracted_content)
        # extracted_data contains the structured fields
    except json.JSONDecodeError:
        logger.warning("Failed to parse extracted content", extra={"url": url})
```

### Fallback Pattern

```python
async def extract_p0_fields_fallback(
    markdown: str,
    product_name: str,
    existing_extraction: Optional[Dict] = None
) -> Dict:
    """Extract P0 fields, using existing extraction if available."""
    
    if existing_extraction:
        p0_data = existing_extraction.get("p0_fields", {})
        missing = [f for f in ["roast_level", "process", "bean_species"] 
                   if not p0_data.get(f)]
        if not missing:
            return p0_data  # All fields present
    
    # Direct LLM call for missing fields
    # ... existing LLM extraction logic ...
```

---

## Cost Analysis

**Primary Extraction (Crawl4ai):**
- Cost: ~$0.01 per product
- Success rate: ~80-90% (estimated)
- Uses markdown (token-efficient)

**Fallback Extraction (Direct LLM):**
- Cost: ~$0.01 per product (only for missing fields)
- Usage: ~10-20% of products (estimated)
- Cost: ~$0.001-0.002 per product average

**Total Cost:** ~$0.011-0.012 per product (with 50% cache: ~$0.0055-0.006)

---

## Next Steps

1. **Update Epic 2 Story 2.1** to add extraction strategy
2. **Update Epic 3 Stories 3.1-3.3** to implement fallback logic
3. **Test extraction accuracy** with sample products
4. **Monitor cost** and adjust if needed

---

*Status: Ready for Implementation*

