"""
TDD test for MCP URL configuration validation.
This test validates that:
1. docker-compose.yml mcp healthcheck uses /health endpoint (not /sse)
2. docker-compose.yml agents service MCP_URL uses /mcp endpoint (not /sse)
3. .env file MCP_URL uses /mcp endpoint (not /sse)
"""
import os
import yaml


def test_docker_compose_mcp_healthcheck_url():
    """Test that MCP healthcheck uses /health endpoint."""
    compose_path = os.path.join(os.path.dirname(__file__), '..', 'docker-compose.yml')

    with open(compose_path, 'r') as f:
        compose = yaml.safe_load(f)

    mcp_healthcheck = compose['services']['mcp']['healthcheck']['test']
    healthcheck_str = ' '.join(mcp_healthcheck)

    # Should use /health endpoint, NOT /sse
    assert "'http://localhost:8002/health'" in healthcheck_str, \
        f"Expected healthcheck to use /health endpoint, got: {healthcheck_str}"
    assert "'http://localhost:8002/sse'" not in healthcheck_str, \
        f"Healthcheck should NOT use /sse endpoint, got: {healthcheck_str}"


def test_docker_compose_agents_mcp_url():
    """Test that agents service MCP_URL uses /mcp endpoint."""
    compose_path = os.path.join(os.path.dirname(__file__), '..', 'docker-compose.yml')

    with open(compose_path, 'r') as f:
        compose = yaml.safe_load(f)

    # Check in environment section
    agents_env = compose['services']['agents'].get('environment', [])
    mcp_url = None
    for env_var in agents_env:
        if env_var.startswith('MCP_URL='):
            mcp_url = env_var.split('=', 1)[1]
            break

    # Should use /mcp endpoint, NOT /sse
    assert mcp_url is not None, "MCP_URL not found in agents environment"
    assert mcp_url == 'http://mcp:8002/mcp', \
        f"Expected MCP_URL to be 'http://mcp:8002/mcp', got: {mcp_url}"
    assert not mcp_url.endswith('/sse'), \
        f"MCP_URL should NOT use /sse endpoint, got: {mcp_url}"


def test_env_mcp_url():
    """Test that .env file MCP_URL uses /mcp endpoint."""
    env_path = os.path.join(os.path.dirname(__file__), '..', '.env')

    with open(env_path, 'r') as f:
        env_lines = f.readlines()

    mcp_url = None
    for line in env_lines:
        line = line.strip()
        if line.startswith('MCP_URL='):
            mcp_url = line.split('=', 1)[1]
            break

    # Should use /mcp endpoint, NOT /sse
    assert mcp_url is not None, "MCP_URL not found in .env file"
    assert mcp_url == 'http://mcp:8002/mcp', \
        f"Expected MCP_URL to be 'http://mcp:8002/mcp', got: {mcp_url}"
    assert not mcp_url.endswith('/sse'), \
        f"MCP_URL should NOT use /sse endpoint, got: {mcp_url}"


if __name__ == '__main__':
    # Run tests and report results
    import sys

    tests = [
        ("docker-compose.yml MCP healthcheck URL", test_docker_compose_mcp_healthcheck_url),
        ("docker-compose.yml agents MCP_URL", test_docker_compose_agents_mcp_url),
        (".env MCP_URL", test_env_mcp_url),
    ]

    failed = []
    for name, test_func in tests:
        try:
            test_func()
            print(f"✓ {name}: PASS")
        except AssertionError as e:
            print(f"✗ {name}: FAIL - {e}")
            failed.append(name)
        except Exception as e:
            print(f"✗ {name}: ERROR - {e}")
            failed.append(name)

    if failed:
        print(f"\n{len(failed)} test(s) failed")
        sys.exit(1)
    else:
        print(f"\nAll {len(tests)} tests passed!")
        sys.exit(0)
