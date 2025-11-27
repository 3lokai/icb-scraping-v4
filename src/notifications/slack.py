"""Slack webhook integration for critical error alerts.

This module provides Slack notification functionality for the ICB Scraping System v4.
Alerts are sent to Slack when critical errors occur (run failures, high error rates,
system failures). The webhook URL is optional - if not configured, alerts are skipped
gracefully without raising exceptions.
"""

import os
from datetime import datetime
from typing import Any, Dict, Optional

import requests

from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)

# Alert level color mapping
ALERT_COLORS = {
    "error": "#E53935",  # Red
    "warning": "#FB8C00",  # Amber
    "info": "#43A047",  # Green
}

# Valid alert levels
VALID_LEVELS = {"error", "warning", "info"}


class SlackNotifier:
    """Slack webhook integration for critical error alerts.
    
    This class sends alerts to Slack when critical errors occur. The webhook URL
    is read from the SLACK_WEBHOOK_URL environment variable. If not configured,
    alerts are skipped gracefully without raising exceptions.
    
    Example:
        >>> notifier = SlackNotifier()
        >>> notifier.send_alert(
        ...     level="error",
        ...     message="Run failed: test-run-id",
        ...     context={"run_id": "test-run-id", "roaster_id": "roaster-123"}
        ... )
    """
    
    def __init__(self) -> None:
        """Initialize SlackNotifier.
        
        Reads SLACK_WEBHOOK_URL from environment variables. If not set or empty,
        sets webhook_url to None (doesn't raise exception).
        """
        webhook_url = os.getenv("SLACK_WEBHOOK_URL", "").strip()
        self.webhook_url = webhook_url if webhook_url else None
        
        if not self.webhook_url:
            _logger.warning("Slack webhook URL not configured, alerts will be skipped")
    
    def send_alert(
        self,
        level: str,
        message: str,
        context: Dict[str, Any],
    ) -> None:
        """Send an alert to Slack.
        
        Formats the alert message using Slack's block kit format with attachments.
        Includes context fields and color-coded attachments based on alert level.
        
        Args:
            level: Alert level, must be one of: "error", "warning", "info".
                Raises ValueError for invalid levels.
            message: Alert message text.
            context: Dictionary containing context fields:
                - run_id (optional): Run ID (UUID string)
                - roaster_id (optional): Roaster ID (UUID string)
                - product_id (optional): Product ID (UUID string)
                - error_message (optional): Detailed error message
                - error_type (optional): Exception class name
                - timestamp (optional): ISO 8601 format timestamp
                - Additional fields as needed (e.g., error_count, products_found, error_rate)
        
        Raises:
            ValueError: If level is not one of the valid alert levels.
        
        Note:
            - If webhook URL is not configured, logs warning and returns early
            - All webhook errors are caught and logged (doesn't raise exceptions)
            - Returns None (void method)
        """
        # Validate alert level
        if level not in VALID_LEVELS:
            raise ValueError(
                f"Invalid alert level: {level}. Must be one of: {', '.join(VALID_LEVELS)}"
            )
        
        # Check if webhook URL is configured
        if not self.webhook_url:
            _logger.warning("Slack webhook URL not configured, skipping alert")
            return
        
        # Get color for alert level
        color = ALERT_COLORS.get(level, "#808080")  # Default to gray if level not in mapping
        
        # Build title with emoji based on level
        emoji_map = {
            "error": "🔴",
            "warning": "🟡",
            "info": "🟢",
        }
        emoji = emoji_map.get(level, "ℹ️")
        title = f"{emoji} Scraping System - {message.split(':')[0] if ':' in message else 'Alert'}"
        
        # Build Slack fields from context
        fields = []
        field_order = [
            "run_id",
            "roaster_id",
            "product_id",
            "error_count",
            "products_found",
            "error_rate",
            "error_type",
            "error_message",
            "api_endpoint",
            "retry_count",
            "operation",
        ]
        
        # Add ordered fields first
        for field_name in field_order:
            if field_name in context and context[field_name] is not None:
                value = str(context[field_name])
                # Format error_rate as percentage if present
                if field_name == "error_rate" and isinstance(context[field_name], (int, float)):
                    value = f"{context[field_name]:.2f}%"
                fields.append({
                    "title": field_name.replace("_", " ").title(),
                    "value": value,
                    "short": True,
                })
        
        # Add any remaining context fields
        for key, value in context.items():
            if key not in field_order and value is not None:
                fields.append({
                    "title": key.replace("_", " ").title(),
                    "value": str(value),
                    "short": True,
                })
        
        # Build Slack attachment payload
        attachment = {
            "color": color,
            "title": title,
            "text": message,
            "fields": fields,
            "ts": int(datetime.utcnow().timestamp()),
        }
        
        # Build Slack webhook payload
        payload = {
            "attachments": [attachment],
        }
        
        # Send to Slack webhook
        try:
            response = requests.post(
                self.webhook_url,
                json=payload,
                timeout=10.0,  # 10 second timeout
            )
            response.raise_for_status()  # Raises HTTPError for 4xx/5xx responses
            
            # Log successful alert
            _logger.info(
                "Slack alert sent successfully",
                extra={
                    "level": level,
                    "sent": True,
                    "webhook": self.webhook_url,
                }
            )
            
        except requests.Timeout:
            error_msg = f"Slack webhook timeout: {self.webhook_url}"
            _logger.error(
                error_msg,
                extra={
                    "error": "Timeout",
                    "webhook": self.webhook_url,
                    "level": level,
                }
            )
        except requests.HTTPError as e:
            error_msg = f"Slack webhook HTTP error: {e.response.status_code if e.response else 'unknown'}"
            _logger.error(
                error_msg,
                extra={
                    "error": str(e),
                    "webhook": self.webhook_url,
                    "level": level,
                    "status_code": e.response.status_code if e.response else None,
                }
            )
        except requests.RequestException as e:
            error_msg = f"Slack webhook request error: {str(e)}"
            _logger.error(
                error_msg,
                extra={
                    "error": str(e),
                    "webhook": self.webhook_url,
                    "level": level,
                }
            )
        except Exception as e:
            # Catch any other unexpected errors
            error_msg = f"Unexpected error sending Slack alert: {str(e)}"
            _logger.error(
                error_msg,
                extra={
                    "error": str(e),
                    "webhook": self.webhook_url,
                    "level": level,
                },
                exc_info=True,
            )

