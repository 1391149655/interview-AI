def test_observer_records_run_and_tool_metrics():
    from app.observability import Observer

    observer = Observer()
    observer.record("tool.call", {"name": "retrieve_rubric", "status": "success"})
    observer.record("run.complete", {"tokens": 100, "cost_usd": 0.01})

    assert observer.count("tool.call") == 1
    assert observer.count("run.complete") == 1
    assert observer.last("run.complete")["cost_usd"] == 0.01
