"""
core/response_validator.py
Validates and sanitizes LLM responses before returning to user.
Strips ChatML artifacts, hallucinated claims, and role-label leaks.
"""

import re


class ResponseValidator:
    """Validates and sanitizes LLM responses before returning to user."""

    FORBIDDEN_PATTERNS = [
        r"I remember that you",          # Hallucinated memory claims
        r"As I recall",
        r"I know for a fact",
        r"As an AI(?: language model)?",  # Generic AI disclaimers
        r"As a large language model",
    ]

    # ChatML template artifacts that sometimes leak into output
    CHATML_ARTIFACTS = re.compile(r'<\|im_(?:start|end)\|>(?:system|user|assistant)?')

    # Role-label leaks (model repeating conversation structure)
    ROLE_LEAK = re.compile(r'^(?:Aurora|Assistant|User|System)\s*:\s*', re.IGNORECASE | re.MULTILINE)

    def validate(self, response: str, intent: str) -> tuple[bool, str]:
        """
        Validate response.
        Returns (is_valid, sanitized_response)
        """
        sanitized = response

        # 0. Strip ChatML artifacts
        sanitized = self.CHATML_ARTIFACTS.sub('', sanitized)

        # 1. Strip role-label leaks
        sanitized = self.ROLE_LEAK.sub('', sanitized)

        # 2. Check for hallucinated memory claims / AI disclaimers
        for pattern in self.FORBIDDEN_PATTERNS:
            if re.search(pattern, sanitized, re.IGNORECASE):
                sanitized = re.sub(
                    pattern,
                    "Based on what I have stored",
                    sanitized,
                    flags=re.IGNORECASE
                )

        # 3. Clean up extra whitespace from stripping
        sanitized = re.sub(r'\n{3,}', '\n\n', sanitized).strip()

        # 4. Ensure response isn't empty
        if not sanitized.strip():
            return False, "I'm not sure how to respond to that."

        return True, sanitized
