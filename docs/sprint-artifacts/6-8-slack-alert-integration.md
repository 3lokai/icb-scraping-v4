# Story 6.8: Slack Alert Integration

Status: done

## Story

As a **operations team member**,  
I want **to receive Slack alerts for critical errors**,  
So that **I can fix issues quickly**.

## Acceptance Criteria

1. **AC1:** Given Slack webhook URL is configured, when a critical error occurs, then `src/notifications/slack.py` contains `SlackNotifier` class:
   - Class: `SlackNotifier` with `__init__()` method that reads `SLACK_WEBHOOK_URL` from environment variables (optional, doesn't raise if missing)
   - Method: `send_alert(level: str, message: str, context: Dict[str, Any]) -> None` that:
     - Formats message with error details using Slack's block kit format
     - Includes context fields: `run_id`, `roaster_id`, `product_id`, `error_message`, `error_type`, `timestamp`
     - Sends to Slack webhook URL via `requests.post()` with JSON payload
     - Handles webhook errors gracefully (catches exceptions, logs error, doesn't crash system)
     - Returns `None` (void method)
   - Alert levels: `"error"`, `"warning"`, `"info"` (validated, raises `ValueError` for invalid levels)
   - Logs alert sending: Structured log with `{"level": level, "sent": success, "webhook": webhook_url}` using `get_logger(__name__)` from `src.utils.logging`
   - If webhook URL not configured, logs warning and returns early (doesn't raise exception)

2. **AC2:** Given Slack webhook URL is configured, when a critical error occurs, then alerts are sent for critical errors only:
   - Run failures: When `scrape_runs.status = "fail"` (detected in orchestrator after run completion)
   - High error rate: When error rate >10% in run (calculated as `errors / products_found > 0.10`)
   - System failures: Database connection failures, API failures (DeepSeek, Supabase), adapter initialization failures
   - Alerts are NOT sent for: Warnings, partial runs with low error rates (<10%), non-critical errors

3. **AC3:** Given Slack webhook URL is configured, when a critical error occurs, then alerts include sufficient context:
   - Message title: Clear title indicating error type (e.g., "Run Failed", "High Error Rate", "System Failure")
   - Error message: Detailed error message from exception or log
   - Context fields: `run_id` (UUID string), `roaster_id` (UUID string, optional), `product_id` (UUID string, optional), `error_type` (exception class name), `timestamp` (ISO 8601 format)
   - Run statistics: For run failures, include `products_found`, `errors`, `error_rate` (percentage)
   - Slack formatting: Uses Slack's block kit format with color-coded attachments (red for error, amber for warning, green for info)

4. **AC4:** Given Slack webhook URL is configured, when webhook errors occur, then errors don't crash the system:
   - Network errors: Catches `requests.RequestException` and logs error (doesn't raise)
   - HTTP errors: Catches `requests.HTTPError` (4xx, 5xx) and logs error with status code (doesn't raise)
   - Timeout errors: Catches `requests.Timeout` and logs error (doesn't raise)
   - Invalid webhook URL: Catches `requests.InvalidURL` and logs error (doesn't raise)
   - All exceptions caught: Uses try/except block around `requests.post()` call
   - Error logging: Logs error with context: `{"error": error_message, "webhook": webhook_url, "level": level}` using `get_logger(__name__).error()`

5. **AC5:** Given Slack webhook URL is configured, when alerts are sent, then alerts are formatted clearly in Slack:
   - Message format: Uses Slack's block kit format with attachments
   - Color coding: Red `#E53935` for error, Amber `#FB8C00` for warning, Green `#43A047` for info
   - Title: Bold title with error type (e.g., "🔴 Scraping System - Run Failed")
   - Fields: Context fields displayed as Slack fields (short format for compact display)
   - Timestamp: Unix timestamp for Slack's timestamp display
   - Message body: Error message in main text field
   - Formatting: Properly escaped special characters, JSON payload valid

6. **AC6:** Given orchestrator completes a run, when run status is "fail", then Slack alert is triggered:
   - Integration point: After `finish_scrape_run()` call in `src/orchestrator/scraping_orchestrator.py`
   - Alert trigger: Check `status == "fail"` after run completion
   - Alert context: Include `run_id`, `roaster_id` (from run record), `error_count`, `products_found`, `error_rate` (calculated)
   - Alert message: "Run failed: [run_id] for roaster [roaster_name] with [error_count] errors ([error_rate]% error rate)"
   - Alert sent: Call `SlackNotifier().send_alert(level="error", message=message, context=context)`

7. **AC7:** Given orchestrator completes a run, when error rate >10%, then Slack alert is triggered:
   - Integration point: After `finish_scrape_run()` call in `src/orchestrator/scraping_orchestrator.py`
   - Error rate calculation: `error_rate = (stats["errors"] / stats["products_found"]) * 100` if `products_found > 0`
   - Alert trigger: Check `error_rate > 10.0` after run completion (even if status is "partial")
   - Alert context: Include `run_id`, `roaster_id`, `error_count`, `products_found`, `error_rate` (percentage)
   - Alert message: "High error rate: [run_id] for roaster [roaster_name] has [error_rate]% error rate ([error_count] errors / [products_found] products)"
   - Alert sent: Call `SlackNotifier().send_alert(level="error", message=message, context=context)`

8. **AC8:** Given system encounters a critical failure, when database connection fails, then Slack alert is triggered:
   - Integration point: In `src/database/supabase_client.py` when connection fails
   - Alert trigger: Catch `DatabaseError` or connection exceptions during critical operations
   - Alert context: Include `error_type`, `error_message`, `operation` (e.g., "run_start", "product_upsert")
   - Alert message: "System failure: Database connection failed during [operation]: [error_message]"
   - Alert sent: Call `SlackNotifier().send_alert(level="error", message=message, context=context)`

9. **AC9:** Given system encounters a critical failure, when API failures occur, then Slack alert is triggered:
   - Integration point: In `src/extractors/llm_extractor.py` when DeepSeek API fails critically
   - Alert trigger: Catch critical API errors (not rate limits, but actual failures like 500 errors, timeouts after retries)
   - Alert context: Include `error_type`, `error_message`, `api_endpoint`, `retry_count`
   - Alert message: "System failure: API failure for [api_endpoint] after [retry_count] retries: [error_message]"
   - Alert sent: Call `SlackNotifier().send_alert(level="error", message=message, context=context)`

10. **AC10:** Given Slack webhook URL is not configured, when alerts are attempted, then system continues normally:
    - No webhook URL: If `SLACK_WEBHOOK_URL` environment variable is not set or empty
    - Behavior: `SlackNotifier.__init__()` sets `webhook_url = None` (doesn't raise exception)
    - Alert attempt: `send_alert()` checks if `webhook_url is None`, logs warning, returns early
    - Warning log: `get_logger(__name__).warning("Slack webhook URL not configured, skipping alert")`
    - System continues: No exceptions raised, system continues normal operation

## Tasks / Subtasks

- [x] Task 1: Implement SlackNotifier class (AC: #1, #4, #5, #10)
  - [x] Create `src/notifications/slack.py` file
  - [x] Implement `SlackNotifier` class with `__init__()` method
  - [x] Read `SLACK_WEBHOOK_URL` from environment variables (optional, doesn't raise if missing)
  - [x] Implement `send_alert(level: str, message: str, context: Dict[str, Any]) -> None` method
  - [x] Validate alert level (`"error"`, `"warning"`, `"info"`), raise `ValueError` for invalid levels
  - [x] Format message using Slack's block kit format with attachments
  - [x] Include context fields: `run_id`, `roaster_id`, `product_id`, `error_message`, `error_type`, `timestamp`
  - [x] Color coding: Red `#E53935` for error, Amber `#FB8C00` for warning, Green `#43A047` for info
  - [x] Send to Slack webhook URL via `requests.post()` with JSON payload
  - [x] Handle webhook errors gracefully (catch all exceptions, log error, don't raise)
  - [x] Log alert sending: Structured log with `{"level": level, "sent": success, "webhook": webhook_url}`
  - [x] If webhook URL not configured, log warning and return early (doesn't raise exception)
  - [ ] Test SlackNotifier class with mock webhook URL

- [x] Task 2: Integrate Slack alerts for run failures (AC: #2, #6)
  - [x] Add import: `from src.notifications.slack import SlackNotifier` in `src/orchestrator/scraping_orchestrator.py`
  - [x] After `finish_scrape_run()` call, check if `status == "fail"`
  - [x] If run failed, calculate error rate: `error_rate = (stats["errors"] / stats["products_found"]) * 100` if `products_found > 0`
  - [x] Build alert context: `{"run_id": run_id, "roaster_id": roaster_id, "error_count": stats["errors"], "products_found": stats["products_found"], "error_rate": error_rate}`
  - [x] Build alert message: "Run failed: [run_id] for roaster [roaster_name] with [error_count] errors ([error_rate]% error rate)"
  - [x] Call `SlackNotifier().send_alert(level="error", message=message, context=context)`
  - [x] Wrap in try/except to ensure alert failures don't crash orchestrator
  - [ ] Test run failure alert integration

- [x] Task 3: Integrate Slack alerts for high error rates (AC: #2, #7)
  - [x] After `finish_scrape_run()` call, calculate error rate: `error_rate = (stats["errors"] / stats["products_found"]) * 100` if `products_found > 0`
  - [x] Check if `error_rate > 10.0` (even if status is "partial")
  - [x] If high error rate, build alert context: `{"run_id": run_id, "roaster_id": roaster_id, "error_count": stats["errors"], "products_found": stats["products_found"], "error_rate": error_rate}`
  - [x] Build alert message: "High error rate: [run_id] for roaster [roaster_name] has [error_rate]% error rate ([error_count] errors / [products_found] products)"
  - [x] Call `SlackNotifier().send_alert(level="error", message=message, context=context)`
  - [x] Wrap in try/except to ensure alert failures don't crash orchestrator
  - [ ] Test high error rate alert integration

- [x] Task 4: Integrate Slack alerts for database connection failures (AC: #2, #8)
  - [x] Add import: `from src.notifications.slack import SlackNotifier` in `src/database/supabase_client.py`
  - [x] Identify critical database operations (connection initialization, run start, product upsert)
  - [x] Catch `DatabaseError` or connection exceptions during critical operations
  - [x] Build alert context: `{"error_type": type(e).__name__, "error_message": str(e), "operation": operation_name}`
  - [x] Build alert message: "System failure: Database connection failed during [operation]: [error_message]"
  - [x] Call `SlackNotifier().send_alert(level="error", message=message, context=context)`
  - [x] Wrap in try/except to ensure alert failures don't crash database operations
  - [ ] Test database failure alert integration

- [x] Task 5: Integrate Slack alerts for API failures (AC: #2, #9)
  - [x] Add import: `from src.notifications.slack import SlackNotifier` in `src/extractors/llm_extractor.py`
  - [x] Identify critical API failures (not rate limits, but actual failures like 500 errors, timeouts after retries)
  - [x] Catch critical API errors after all retries exhausted
  - [x] Build alert context: `{"error_type": type(e).__name__, "error_message": str(e), "api_endpoint": endpoint, "retry_count": retry_count}`
  - [x] Build alert message: "System failure: API failure for [api_endpoint] after [retry_count] retries: [error_message]"
  - [x] Call `SlackNotifier().send_alert(level="error", message=message, context=context)`
  - [x] Wrap in try/except to ensure alert failures don't crash extraction
  - [ ] Test API failure alert integration

- [x] Task 6: Update environment variable template (AC: #1, #10)
  - [x] Check if `.env.example` exists, create if missing
  - [x] Add `SLACK_WEBHOOK_URL` environment variable to `.env.example` with comment: "# Optional: Slack webhook URL for critical error alerts"
  - [x] Document in README or setup instructions that `SLACK_WEBHOOK_URL` is optional
  - [x] Test environment variable loading

- [x] Task 7: Add logging integration (AC: #1, #4)
  - [x] Use `get_logger(__name__)` from `src.utils.logging` in `SlackNotifier` class
  - [x] Log alert sending: `logger.info({"level": level, "sent": success, "webhook": webhook_url})`
  - [x] Log webhook errors: `logger.error({"error": error_message, "webhook": webhook_url, "level": level})`
  - [x] Log missing webhook URL: `logger.warning("Slack webhook URL not configured, skipping alert")`
  - [ ] Test logging integration

- [ ] Task 8: Test Slack alert integration end-to-end (AC: #1, #2, #3, #4, #5, #6, #7, #8, #9, #10)
  - [ ] Test SlackNotifier with valid webhook URL (mock webhook or test Slack channel)
  - [ ] Test SlackNotifier with invalid webhook URL (error handling)
  - [ ] Test SlackNotifier with missing webhook URL (graceful handling)
  - [ ] Test run failure alert (trigger run failure, verify alert sent)
  - [ ] Test high error rate alert (trigger high error rate, verify alert sent)
  - [ ] Test database failure alert (simulate database failure, verify alert sent)
  - [ ] Test API failure alert (simulate API failure, verify alert sent)
  - [ ] Test alert formatting in Slack (verify message format, color coding, context fields)
  - [ ] Test alert failures don't crash system (verify exceptions caught, system continues)

## Technical Notes

- **Slack Webhook Format:** Use Slack's block kit format with attachments. Example payload:
  ```python
  {
    "attachments": [{
      "color": "#E53935",  # Red for error
      "title": "🔴 Scraping System - Run Failed",
      "text": "Run failed: [run_id] for roaster [roaster_name] with [error_count] errors",
      "fields": [
        {"title": "Run ID", "value": run_id, "short": True},
        {"title": "Roaster ID", "value": roaster_id, "short": True},
        {"title": "Error Count", "value": str(error_count), "short": True},
        {"title": "Error Rate", "value": f"{error_rate}%", "short": True}
      ],
      "ts": int(datetime.now().timestamp())
    }]
  }
  ```

- **Error Rate Calculation:** `error_rate = (stats["errors"] / stats["products_found"]) * 100` if `products_found > 0`, else `0.0`. Handle division by zero.

- **Alert Levels:** Valid levels are `"error"`, `"warning"`, `"info"`. Raise `ValueError` for invalid levels.

- **Integration Points:**
  - **Run Failures:** After `finish_scrape_run()` in `src/orchestrator/scraping_orchestrator.py` (check `status == "fail"`)
  - **High Error Rates:** After `finish_scrape_run()` in `src/orchestrator/scraping_orchestrator.py` (check `error_rate > 10.0`)
  - **Database Failures:** In `src/database/supabase_client.py` when connection fails during critical operations
  - **API Failures:** In `src/extractors/llm_extractor.py` when DeepSeek API fails critically (after retries)

- **Error Handling:** All alert calls must be wrapped in try/except blocks to ensure alert failures don't crash the system. Log errors but don't raise exceptions.

- **Configuration:** `SLACK_WEBHOOK_URL` environment variable is optional. If not set, `SlackNotifier` logs warning and returns early (doesn't raise exception).

- **Dependencies:** 
  - `requests>=2.31.0` (already in requirements.txt)
  - `src.utils.logging` for structured logging

- **Reference Documents:**
  - Epic 6 Tech Spec: `docs/sprint-artifacts/tech-spec-epic-6.md` (AC6.8)
  - Epic 5 Tech Spec: `docs/sprint-artifacts/tech-spec-epic-5.md` (orchestrator integration)
  - Architecture: `docs/architecture.md` (Slack integration section)
  - Epics Document: `docs/epics.md` (Story 6.8 definition)

## Dependencies

- **Prerequisites:** 
  - Story 5.1 (Scraping Orchestrator Core Logic) - Must exist to detect run failures
  - Story 6.1 (Streamlit App Structure) - Dashboard structure must exist (for context, not direct dependency)
- **Related Stories:**
  - Story 6.4 (Error Tracking Page) - Alerts complement error tracking
  - Story 6.7 (Logs Page) - Alerts complement log viewing
- **Components:** 
  - `src/orchestrator/scraping_orchestrator.py` - Run failure detection
  - `src/database/supabase_client.py` - Database failure detection
  - `src/extractors/llm_extractor.py` - API failure detection
- **External Services:** 
  - Slack webhook URL (optional, configured via environment variable)
- **RPC Functions:** None required (alerts are read-only notifications)

## Out of Scope

- Email notifications (Slack only for alerts)
- SMS notifications (Slack only for alerts)
- Alert aggregation and deduplication (each alert sent individually)
- Alert acknowledgment and resolution tracking (basic alerts only)
- Alert routing to different Slack channels (single webhook URL)
- Alert filtering by severity threshold (all critical errors trigger alerts)
- Alert rate limiting (no throttling, all critical errors trigger alerts)
- Alert history and audit trail (alerts sent, not stored)
- Dashboard integration for alert management (alerts sent to Slack only)
- Webhook retry logic (single attempt, log failure if webhook fails)

---

## Dev Notes

### Learnings from Previous Stories

**From Story 5.1 (Scraping Orchestrator Core Logic) (Status: done)**

- **Run Status Logic:** Run status determined after run completion: `"ok"` (no errors), `"partial"` (some errors), `"fail"` (critical failure). Status set in `finish_scrape_run()` call.
- **Error Counting:** Errors tracked in `stats["errors"]` counter, incremented throughout processing. Error rate calculated as `errors / products_found * 100`.
- **Integration Point:** After `finish_scrape_run()` call in `src/orchestrator/scraping_orchestrator.py` is the right place to check for run failures and high error rates.

[Source: docs/sprint-artifacts/5-1-scraping-orchestrator-core-logic.md]

**From Story 6.4 (Error Tracking Page) (Status: done)**

- **Error Context:** Errors include context fields: `run_id`, `roaster_id`, `product_id`, `error_message`, `error_type`. These should be included in Slack alerts for context.
- **Error Types:** Critical errors include: Run failures, high error rates, system failures. These are the triggers for Slack alerts.

[Source: docs/sprint-artifacts/6-4-error-tracking-page.md]

### Project Structure Notes

- **Notifications Directory:** `src/notifications/` directory already exists with `__init__.py` file. Create `slack.py` in this directory.
- **Logging System:** Use structured logging via `get_logger(__name__)` from `src.utils.logging` for all logging in `SlackNotifier` class.
- **Environment Variables:** `SLACK_WEBHOOK_URL` should be added to `.env.example` as optional configuration.

### References

- **Epic 6 Tech Spec:** [Source: docs/sprint-artifacts/tech-spec-epic-6.md] - Complete Epic 6 technical specification with detailed design, component library, integration points, error handling patterns, and implementation notes. Key sections: AC6.8 (Slack Alert Integration), Implementation Notes (Story 6.8)
- **Epic 5 Tech Spec:** [Source: docs/sprint-artifacts/tech-spec-epic-5.md] - Orchestrator integration details, run status logic, error handling patterns
- **Story 5.1 (Scraping Orchestrator Core Logic):** [Source: docs/sprint-artifacts/5-1-scraping-orchestrator-core-logic.md] - Run failure detection, error counting, status determination
- **Story 6.4 (Error Tracking Page):** [Source: docs/sprint-artifacts/6-4-error-tracking-page.md] - Error context, error types, critical error definitions
- **Architecture Document:** [Source: docs/architecture.md] - Slack integration section, notification patterns
- **Epics Document:** [Source: docs/epics.md] - Story 6.8 definition with acceptance criteria

