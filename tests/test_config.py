import json

import pytest
import mybot.config as config_module

from mybot.config import load_config


def test_load_nested_nanobot_style_config(tmp_path) -> None:
    root_dir = tmp_path / "workspace"
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "root_dir": str(root_dir),
                "agents": {
                    "defaults": {
                        "model": "Pro/moonshotai/Kimi-K2.5",
                        "provider": "siliconflow",
                        "temperature": 0.1,
                        "memoryWindow": 6,
                    }
                },
                "channels": {
                    "qq": {
                        "enabled": True,
                        "type": "onebot_v11",
                        "host": "0.0.0.0",
                        "port": 18790,
                        "apiBase": "http://127.0.0.1:3000",
                        "appId": "102921472",
                        "secret": "demo-secret",
                        "allowFrom": ["123456"],
                        "startupNotify": {
                            "enabled": True,
                            "to": ["123456"],
                            "message": "我已经上线了。",
                        },
                    }
                },
                "providers": {
                    "siliconflow": {
                        "apiKey": "demo-key",
                        "apiBase": "https://api.siliconflow.cn/v1",
                    }
                },
                "taskModels": {
                    "defaults": {
                        "chat": "kimi_k2_5",
                        "reasoning": "deepseek_v3_2",
                        "image_edit": "qwen_image_edit_2509",
                        "video_generate": "wan_t2v_a14b",
                    },
                    "presets": {
                        "kimi_k2_5": {
                            "provider": "siliconflow",
                            "model": "Pro/moonshotai/Kimi-K2.5",
                            "endpoint": "/chat/completions",
                            "requestFormat": "openai_chat",
                            "defaultPayload": {"temperature": 0.1, "stream": False},
                        },
                        "deepseek_v3_2": {
                            "provider": "siliconflow",
                            "model": "Pro/deepseek-ai/DeepSeek-V3.2",
                            "endpoint": "/chat/completions",
                            "requestFormat": "openai_chat",
                            "defaultPayload": {"temperature": 0.1, "stream": False},
                        },
                        "qwen_image_edit_2509": {
                            "provider": "siliconflow",
                            "model": "Qwen/Qwen-Image-Edit-2509",
                            "endpoint": "/images/generations",
                            "requestFormat": "siliconflow_image_generation",
                            "defaultPayload": {"num_inference_steps": 20, "cfg": 4},
                        },
                        "wan_t2v_a14b": {
                            "provider": "siliconflow",
                            "model": "Wan-AI/Wan2.2-T2V-A14B",
                            "endpoint": "/video/submit",
                            "requestFormat": "siliconflow_video_submit",
                            "defaultPayload": {"image_size": "1280x720"},
                        },
                    },
                },
                "tools": {
                    "web": {
                        "proxy": None,
                        "search": {
                            "provider": "baidu_ai_search",
                            "apiKey": "demo-baidu-key",
                            "maxResults": 5,
                            "timeoutSeconds": 10,
                            "baseUrl": "https://qianfan.baidubce.com",
                            "searchPath": "/v2/ai_search/chat/completions",
                            "authMode": "x_appbuilder_bearer",
                            "model": "ernie-4.5-turbo-32k",
                            "searchSource": "baidu_search_v2",
                            "searchMode": "required",
                            "enableDeepSearch": True,
                            "enableCornerMarkers": False,
                            "cacheEnabled": True,
                            "cacheTtlSeconds": 45,
                            "cacheMaxEntries": 32,
                        }
                    }
                },
                "memory": {
                    "backgroundExtract": {
                        "enabled": True,
                        "debounceSeconds": 12,
                        "minChars": 10,
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.model.provider == "siliconflow"
    assert config.model.base_url == "https://api.siliconflow.cn/v1"
    assert config.model.api_key == "demo-key"
    assert config.model.model == "Pro/moonshotai/Kimi-K2.5"
    assert config.channel.type == "onebot_v11"
    assert config.channel.api_base == "http://127.0.0.1:3000"
    assert config.channel.qq_app_id == "102921472"
    assert config.channel.allow_from == ["123456"]
    assert config.channel.startup_notify_enabled is True
    assert config.channel.startup_notify_to == ["123456"]
    assert config.channel.startup_message == "我已经上线了。"
    assert config.task_models.defaults["chat"] == "kimi_k2_5"
    assert config.task_models.defaults["video_generate"] == "wan_t2v_a14b"
    assert config.task_models.presets["deepseek_v3_2"].model == "Pro/deepseek-ai/DeepSeek-V3.2"
    assert config.task_models.presets["qwen_image_edit_2509"].endpoint == "/images/generations"
    assert config.task_models.presets["wan_t2v_a14b"].default_payload["image_size"] == "1280x720"
    assert config.task_models.presets["kimi_k2_5"].api_key == "demo-key"
    assert config.search.provider == "baidu_ai_search"
    assert config.search.api_key == "demo-baidu-key"
    assert config.search.max_results == 5
    assert config.search.base_url == "https://qianfan.baidubce.com"
    assert config.search.search_path == "/v2/ai_search/chat/completions"
    assert config.search.auth_mode == "x_appbuilder_bearer"
    assert config.search.model == "ernie-4.5-turbo-32k"
    assert config.search.search_source == "baidu_search_v2"
    assert config.search.search_mode == "required"
    assert config.search.enable_deep_search is True
    assert config.search.enable_corner_markers is False
    assert config.search.cache_enabled is True
    assert config.search.cache_ttl_seconds == 45
    assert config.search.cache_max_entries == 32
    assert config.background_memory_extract_enabled is True
    assert config.background_memory_debounce_seconds == 12
    assert config.background_memory_min_chars == 10


def test_load_root_search_config_supports_cache_settings(tmp_path) -> None:
    root_dir = tmp_path / "workspace"
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "root_dir": str(root_dir),
                "search": {
                    "enabled": True,
                    "provider": "baidu_ai_search",
                    "cacheEnabled": False,
                    "cacheTtlSeconds": 12,
                    "cacheMaxEntries": 9,
                },
            }
        ),
        encoding="utf-8",
    )

    config = load_config(config_path)
    assert config.search.cache_enabled is False
    assert config.search.cache_ttl_seconds == 12
    assert config.search.cache_max_entries == 9


def test_load_root_level_official_qq_config_uses_workspace_root(tmp_path) -> None:
    root_dir = tmp_path / "workspace"
    root_dir.mkdir()
    (root_dir / "pyproject.toml").write_text("[project]\nname='demo'\nversion='0.0.0'\n", encoding="utf-8")
    config_path = root_dir / "exconfig.json"
    config_path.write_text(
        json.dumps(
            {
                "agents": {
                    "defaults": {
                        "model": "Pro/moonshotai/Kimi-K2.5",
                        "provider": "siliconflow",
                    }
                },
                "channels": {
                    "qq": {
                        "enabled": True,
                        "appId": "102921472",
                        "secret": "demo-secret",
                        "allowFrom": ["user-openid"],
                        "sandbox": True,
                    }
                },
                "providers": {
                    "siliconflow": {
                        "apiKey": "demo-key",
                        "apiBase": "https://api.siliconflow.cn/v1",
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.paths.root_dir == root_dir
    assert config.channel.type == "qq_official"
    assert config.channel.qq_app_id == "102921472"
    assert config.channel.qq_secret == "demo-secret"
    assert config.channel.allow_from == ["user-openid"]
    assert config.channel.qq_is_sandbox is True


def test_load_config_sensitive_values_can_fallback_to_env(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    root_dir = tmp_path / "workspace"
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "root_dir": str(root_dir),
                "channels": {
                    "qq": {
                        "enabled": True,
                        "type": "qq_official",
                        "appId": "",
                        "secret": "",
                    }
                },
                "providers": {
                    "siliconflow": {
                        "apiKey": "",
                        "apiBase": "https://api.siliconflow.cn/v1",
                    }
                },
                "tools": {
                    "web": {
                        "search": {
                            "enabled": True,
                            "provider": "baidu_ai_search",
                            "apiKey": "",
                        }
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setenv("MYBOT_QQ_APP_ID", "env-app-id")
    monkeypatch.setenv("MYBOT_QQ_SECRET", "env-secret")
    monkeypatch.setenv("MYBOT_API_KEY", "env-model-key")
    monkeypatch.setenv("MYBOT_SEARCH_API_KEY", "env-search-key")

    config = load_config(config_path)

    assert config.channel.qq_app_id == "env-app-id"
    assert config.channel.qq_secret == "env-secret"
    assert config.model.api_key == "env-model-key"
    assert config.search.api_key == "env-search-key"


def test_load_config_can_fallback_to_windows_user_env_store(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    root_dir = tmp_path / "workspace"
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "root_dir": str(root_dir),
                "channels": {
                    "qq": {
                        "enabled": True,
                        "type": "qq_official",
                        "appId": "",
                        "secret": "",
                    }
                },
                "providers": {
                    "siliconflow": {
                        "apiKey": "",
                        "apiBase": "https://api.siliconflow.cn/v1",
                    }
                },
                "tools": {
                    "web": {
                        "search": {
                            "enabled": True,
                            "provider": "baidu_ai_search",
                            "apiKey": "",
                        }
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setenv("MYBOT_QQ_APP_ID", "")
    monkeypatch.setenv("MYBOT_QQ_SECRET", "")
    monkeypatch.setenv("MYBOT_API_KEY", "")
    monkeypatch.setenv("MYBOT_SEARCH_API_KEY", "")

    env_store = {
        "MYBOT_QQ_APP_ID": "registry-app-id",
        "MYBOT_QQ_SECRET": "registry-secret",
        "MYBOT_API_KEY": "registry-model-key",
        "MYBOT_SEARCH_API_KEY": "registry-search-key",
    }
    monkeypatch.setattr(config_module, "_read_windows_user_env", lambda name: env_store.get(name, ""))

    config = load_config(config_path)

    assert config.channel.qq_app_id == "registry-app-id"
    assert config.channel.qq_secret == "registry-secret"
    assert config.model.api_key == "registry-model-key"
    assert config.search.api_key == "registry-search-key"