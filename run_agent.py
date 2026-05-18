"""Entry point for NeuroAgent server."""

import os
import sys

def main():
    try:
        import uvicorn
    except ImportError:
        print("uvicorn not installed. Run: pip install -r requirements.txt")
        sys.exit(1)

    from config import load_config

    cfg = load_config()
    print(f"\n  NeuroAgent v1.0")
    print(f"  Provider : {cfg.provider}")
    if cfg.provider == "ollama":
        print(f"  Model    : {cfg.ollama_model}")
        print(f"  Ollama   : {cfg.ollama_base_url}")
    else:
        print(f"  Model    : {cfg.openrouter_model}")
        key_preview = cfg.openrouter_api_key[:12] + "..." if cfg.openrouter_api_key else "(not set)"
        print(f"  API Key  : {key_preview}")
    print(f"  Workspace: {cfg.workspace_dir}")
    print(f"  Server   : http://{cfg.host}:{cfg.port}")
    print()

    uvicorn.run(
        "agent_server:app",
        host=cfg.host,
        port=cfg.port,
        reload=bool(os.getenv("RELOAD", "")),
    )


if __name__ == "__main__":
    main()
