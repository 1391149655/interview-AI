from datetime import datetime, timedelta, timezone


def test_persistence_stores_session_resume_turn_and_idempotent_run():
    from app.db.models import AgentRun, InterviewSession, InterviewTurn, Resume
    from app.db.session import create_sqlite_session

    db = create_sqlite_session()
    session = InterviewSession(session_id="session-1")
    resume = Resume(
        resume_id="resume-1",
        session_id="session-1",
        content="负责订单系统",
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    turn = InterviewTurn(
        turn_id="turn-1",
        session_id="session-1",
        stage="project",
        question="你负责什么？",
        answer="我负责订单系统缓存优化",
    )
    run = AgentRun(
        run_id="run-1",
        session_id="session-1",
        node_name="evaluate_answer",
        idempotency_key="run-1:evaluate_answer:1",
        status="completed",
    )

    db.add_all([session, resume, turn, run])
    db.commit()

    assert db.query(InterviewSession).count() == 1
    assert db.query(Resume).one().content == "负责订单系统"
    assert db.query(InterviewTurn).one().answer.startswith("我负责")
    assert db.query(AgentRun).one().status == "completed"


def test_agent_run_idempotency_key_is_unique():
    import pytest
    from sqlalchemy.exc import IntegrityError

    from app.db.models import AgentRun
    from app.db.session import create_sqlite_session

    db = create_sqlite_session()
    db.add(
        AgentRun(
            run_id="run-1",
            session_id="session-1",
            node_name="node",
            idempotency_key="same-key",
            status="started",
        )
    )
    db.commit()
    db.add(
        AgentRun(
            run_id="run-2",
            session_id="session-1",
            node_name="node",
            idempotency_key="same-key",
            status="started",
        )
    )

    with pytest.raises(IntegrityError):
        db.commit()
