"""NeuroAgent configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


@dataclass
class AgentConfig:
    """Central configuration for the NeuroAgent system."""

    # LLM provider: "ollama" or "openrouter"
    provider: str = field(default_factory=lambda: os.getenv("LLM_PROVIDER", "openrouter"))

    # OpenRouter settings
    openrouter_api_key: str = field(
        default_factory=lambda: os.getenv("OPENROUTER_API_KEY", "")
    )
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = field(
        default_factory=lambda: os.getenv(
            "OPENROUTER_MODEL", "deepseek/deepseek-chat"
        )
    )

    # Ollama settings
    ollama_base_url: str = field(
        default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    )
    ollama_model: str = field(
        default_factory=lambda: os.getenv("OLLAMA_MODEL", "mistral")
    )

    # Agent settings
    max_iterations: int = 15
    workspace_dir: str = field(
        default_factory=lambda: os.getenv("WORKSPACE_DIR", "./workspace")
    )
    allowed_shell_commands: list[str] = field(default_factory=lambda: [
        "whois", "dig", "nslookup", "host", "ping", "traceroute",
        "curl", "wget", "nmap", "nikto", "theHarvester",
        "sherlock", "subfinder", "amass", "httpx",
        "python", "python3", "pip", "pip3",
        "ls", "cat", "head", "tail", "wc", "grep", "find",
        "echo", "mkdir", "touch", "cp", "mv",
    ])

    # Server settings
    host: str = field(default_factory=lambda: os.getenv("HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.getenv("PORT", "8090")))

    @property
    def is_api_configured(self) -> bool:
        if self.provider == "openrouter":
            return bool(self.openrouter_api_key)
        return True


def load_config() -> AgentConfig:
    return AgentConfig()
