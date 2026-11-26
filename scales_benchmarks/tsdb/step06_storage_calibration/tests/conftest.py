def pytest_configure(config):
    config.addinivalue_line("markers", "integration: asserts on evidence produced by live RF3 cluster executions")
    config.addinivalue_line("markers", "historical: re-validates earlier-step assertions against evidence captured at that time")
