def pytest_configure(config):
    config.addinivalue_line("markers", "integration: asserts on evidence produced by live RF3 cluster executions")
