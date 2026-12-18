"""Comprehensive pytest suite for ResearchMate AI backend, agents, stats, and exports."""

import asyncio
import io
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import httpx
import openpyxl
import pytest

# Configure isolated test database & upload directory before importing app
_TMP_DIR = tempfile.mkdtemp(prefix="researchmate_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR) / 'test_researchmate.db'}"
os.environ["UPLOAD_DIR"] = str(Path(_TMP_DIR) / "uploads")
os.environ["MPLCONFIGDIR"] = str(Path(_TMP_DIR) / "mpl")
os.environ["SECRET_KEY"] = "test-secret-key-for-automated-pytest-suite-2026"
os.environ["GROQ_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""

from app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.db.database import init_db  # noqa: E402
from app.main import app  # noqa: E402

init_db()


class SyncASGITestClient:
    """In-process ASGI test client using httpx.ASGITransport (no loopback sockets needed)."""

    def __init__(self, asgi_app):
        self._app = asgi_app
        self._cookies: httpx.Cookies = httpx.Cookies()

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        async def _run():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self._app),
                base_url="http://testserver",
                cookies=self._cookies,
            ) as ac:
                resp = await ac.request(method, url, **kwargs)
                self._cookies.update(resp.cookies)
                return resp

        return asyncio.run(_run())

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.request("POST", url, **kwargs)

    def delete(self, url: str, **kwargs) -> httpx.Response:
        return self.request("DELETE", url, **kwargs)


@pytest.fixture(scope="module")
def client():
    return SyncASGITestClient(app)


def _register_and_login(client: SyncASGITestClient, email: str, name: str = "Dr. Ada Lovelace") -> str:
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "StrongPassword123",
            "institution": "Analytical Science Lab",
        },
    )
    assert reg.status_code == 201, reg.text
    return reg.json()["access_token"]


def _make_sample_csv_bytes() -> bytes:
    csv_text = (
        "group,dosage_mg,biomarker_score,recovery_days\n"
        "Control,0,42.1,14\n"
        "Control,0,44.5,15\n"
        "Control,0,40.2,16\n"
        "Control,0,43.8,14\n"
        "Control,0,41.0,15\n"
        "Treatment,50,65.4,9\n"
        "Treatment,50,68.1,8\n"
        "Treatment,75,74.2,7\n"
        "Treatment,75,76.0,6\n"
        "Treatment,100,82.5,5\n"
        "Treatment,100,82.5,5\n"  # intentional duplicate row
        "Control,0,,15\n"          # intentional missing value
    )
    return csv_text.encode("utf-8")


def _make_sample_xlsx_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "TrialData"
    ws.append(["cohort", "exposure_hours", "cortisol_ng_ml", "sleep_score"])
    rows = [
        ["Low", 2.0, 12.4, 81],
        ["Low", 2.5, 13.1, 79],
        ["Low", 3.0, 14.0, 77],
        ["High", 6.5, 22.8, 61],
        ["High", 7.0, 24.1, 58],
        ["High", 8.0, 26.5, 54],
    ]
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_health_endpoint(client: SyncASGITestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "healthy"
    assert body["database"] == "connected"


def test_auth_password_validation_login_and_logout(client: SyncASGITestClient):
    # Weak password rejected
    weak = client.post(
        "/api/auth/register",
        json={"full_name": "Test User", "email": "weak@lab.org", "password": "weak"},
    )
    assert weak.status_code in (400, 422)

    token = _register_and_login(client, "researcher1@lab.org")
    headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "researcher1@lab.org"

    # Logout invalidates token
    out = client.post("/api/auth/logout", headers=headers)
    assert out.status_code == 200

    me_after = client.get("/api/auth/me", headers=headers)
    assert me_after.status_code == 401

    # Fresh login succeeds
    login_res = client.post(
        "/api/auth/login",
        json={"email": "researcher1@lab.org", "password": "StrongPassword123"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["access_token"]


def test_provider_encryption_and_masking(client: SyncASGITestClient):
    token = _register_and_login(client, "provider_user@lab.org")
    headers = {"Authorization": f"Bearer {token}"}

    cfg = client.post(
        "/api/providers/configure",
        headers=headers,
        json={"provider": "groq", "api_key": "gsk_supersecretkey1234567890", "model_name": "llama-3.3-70b-versatile"},
    )
    assert cfg.status_code == 200
    items = {item["provider"]: item for item in cfg.json()}
    assert items["groq"]["configured"] is True
    assert items["groq"]["source"] == "user"
    # Key must NEVER be returned in plaintext
    assert "supersecretkey" not in items["groq"]["masked_key"]
    assert items["groq"]["masked_key"].startswith("gsk_")
    assert items["groq"]["masked_key"].endswith("7890")

    del_res = client.delete("/api/providers/groq", headers=headers)
    assert del_res.status_code == 200


def test_project_ownership_csv_xlsx_stats_workflow_and_exports(client: SyncASGITestClient):
    token_a = _register_and_login(client, "owner_a@lab.org", "Owner A")
    token_b = _register_and_login(client, "other_b@lab.org", "Other B")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 1. Create research project
    proj_res = client.post(
        "/api/projects",
        headers=headers_a,
        json={
            "title": "Biomarker Dosage & Recovery Dynamics",
            "question": "How does treatment dosage affect biomarker response and recovery duration?",
            "domain": "Biomedical Science",
            "objectives": "Evaluate dose-response relationships and recovery speed.",
            "ai_provider": "groq",
        },
    )
    assert proj_res.status_code == 201, proj_res.text
    project_id = proj_res.json()["id"]

    # 2. Verify access control blocks User B
    forbidden = client.get(f"/api/projects/{project_id}", headers=headers_b)
    assert forbidden.status_code == 403

    # 3. Reject spoofed xlsx upload
    bad_upload = client.post(
        f"/api/projects/{project_id}/datasets/upload",
        headers=headers_a,
        files={"file": ("bad.xlsx", b"not-a-zip-file", "application/octet-stream")},
    )
    assert bad_upload.status_code == 400

    # 4. Upload real Excel (.xlsx) dataset
    xlsx_res = client.post(
        f"/api/projects/{project_id}/datasets/upload",
        headers=headers_a,
        files={
            "file": (
                "sleep_cortisol.xlsx",
                _make_sample_xlsx_bytes(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert xlsx_res.status_code == 201, xlsx_res.text
    assert xlsx_res.json()["row_count"] == 6
    assert xlsx_res.json()["file_type"] == "xlsx"

    # 5. Upload real CSV dataset
    csv_res = client.post(
        f"/api/projects/{project_id}/datasets/upload",
        headers=headers_a,
        files={"file": ("clinical_trial.csv", _make_sample_csv_bytes(), "text/csv")},
    )
    assert csv_res.status_code == 201, csv_res.text
    ds = csv_res.json()
    dataset_id = ds["id"]
    assert ds["row_count"] == 12
    assert ds["latest_analysis"]["duplicate_count"] == 1
    assert ds["latest_analysis"]["missing_value_report"]["total_missing_cells"] == 1
    assert "dosage_mg" in ds["latest_analysis"]["descriptive_stats"]["numeric"]
    assert ds["latest_analysis"]["chart_data"]["correlation_bars"]

    # 6. Targeted SciPy / Statsmodels statistical test endpoint
    stat_res = client.post(
        f"/api/projects/{project_id}/experiments/run-stats",
        headers=headers_a,
        json={
            "dataset_id": dataset_id,
            "test_type": "pearson_correlation",
            "col_x": "dosage_mg",
            "col_y": "recovery_days",
        },
    )
    assert stat_res.status_code == 200, stat_res.text
    assert stat_res.json()["result"]["statistic"] < -0.8
    assert stat_res.json()["result"]["significant_at_0_05"] is True

    # 7. Run complete 7-agent LangGraph workflow synchronously with mocked Crossref/OpenAlex payload
    mock_lit = {
        "papers": [
            {
                "title": "Dose-Dependent Biomarker Kinetics in Clinical Recovery",
                "authors": ["Elena Vance", "Marcus Chen"],
                "publication_year": 2024,
                "publication_date": "2024-05-12",
                "journal": "Journal of Clinical Biomarkers",
                "doi": "10.1000/jcb.2024.001",
                "source_url": "https://doi.org/10.1000/jcb.2024.001",
                "source_api": "openalex",
                "abstract": "Higher therapeutic dosage correlated strongly with faster recovery timelines.",
                "relevance_score": 0.91,
                "relevance_explanation": "Matched key query terms: dosage, biomarker, recovery.",
                "full_text_available": False,
                "citation_count": 18,
            }
        ],
        "errors": [],
        "total_retrieved": 1,
        "unavailable_full_text_count": 1,
    }

    with patch("app.agents.graph.search_scientific_literature", return_value=mock_lit):
        run_res = client.post(f"/api/projects/{project_id}/run?sync=true", headers=headers_a, json={})

    assert run_res.status_code == 200, run_res.text
    wf = run_res.json()
    assert wf["status"] == "completed"
    assert wf["progress"] == 100
    assert wf["is_demo_mode"] is True
    assert len(wf["agents"]) == 7
    assert all(a["status"] == "completed" for a in wf["agents"])
    assert len(wf["tasks"]) == 6

    # 8. Verify persisted domain outputs across all tabs
    lit_list = client.get(f"/api/projects/{project_id}/literature", headers=headers_a)
    assert lit_list.status_code == 200
    assert len(lit_list.json()) == 1
    assert lit_list.json()[0]["full_text_available"] is False

    hyp_list = client.get(f"/api/projects/{project_id}/hypotheses", headers=headers_a)
    assert hyp_list.status_code == 200
    assert len(hyp_list.json()) >= 1
    assert "H0" in hyp_list.json()[0]["null_hypothesis"]

    exp_list = client.get(f"/api/projects/{project_id}/experiments", headers=headers_a)
    assert exp_list.status_code == 200
    assert len(exp_list.json()) >= 1
    assert exp_list.json()[0]["statistical_results"]["has_computable_results"] is True

    val_list = client.get(f"/api/projects/{project_id}/validation", headers=headers_a)
    assert val_list.status_code == 200
    assert len(val_list.json()) >= 1
    assert val_list.json()[0]["human_verification_required"] is True

    rep_res = client.get(f"/api/projects/{project_id}/report", headers=headers_a)
    assert rep_res.status_code == 200
    sections = rep_res.json()["sections"]
    for key in (
        "title", "abstract", "introduction", "research_problem", "literature_review",
        "research_gap", "hypothesis", "methodology", "data_analysis",
        "experimental_results", "discussion", "validation", "limitations", "conclusion", "references",
    ):
        assert key in sections and len(sections[key]) > 0

    # 9. Verify PDF & DOCX export endpoints
    pdf_res = client.get(f"/api/projects/{project_id}/report/export/pdf", headers=headers_a)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF")

    docx_res = client.get(f"/api/projects/{project_id}/report/export/docx", headers=headers_a)
    assert docx_res.status_code == 200
    assert docx_res.content.startswith(b"PK")

    # 10. Dashboard stats reflects completed project and datasets
    dash_res = client.get("/api/dashboard/stats", headers=headers_a)
    assert dash_res.status_code == 200
    assert dash_res.json()["total_projects"] == 1
    assert dash_res.json()["completed_projects"] == 1
    assert dash_res.json()["uploaded_datasets"] == 2


def test_stats_suite_and_sanitized_csv_export(client: SyncASGITestClient):
    token = _register_and_login(client, "stats_tester@lab.org", "Stats Tester")
    headers = {"Authorization": f"Bearer {token}"}
    proj = client.post(
        "/api/projects",
        headers=headers,
        json={
            "title": "Statistical Suite & Formula Safety",
            "question": "Does group membership and dosage predict recovery?",
            "domain": "Biomedical Science",
        },
    ).json()
    pid = proj["id"]

    # CSV with formula injection attempt and categorical/numeric columns
    csv_bytes = (
        "arm,stage,dose,score\n"
        "A,Early,10,55\n"
        "A,Late,15,58\n"
        "A,Early,20,62\n"
        "B,Late,30,78\n"
        "B,Early,35,81\n"
        "B,Late,=cmd|'/C calc'!A0,85\n"
    ).encode("utf-8")

    # Note: score is numeric, dose has formula string so let's test clean numeric CSV for OLS/t-test + separate formula CSV
    clean_csv = (
        "arm,stage,dose,score\n"
        "A,Early,10,55\n"
        "A,Late,15,58\n"
        "A,Early,20,62\n"
        "B,Late,30,78\n"
        "B,Early,35,81\n"
        "B,Late,40,86\n"
    ).encode("utf-8")
    ds = client.post(
        f"/api/projects/{pid}/datasets/upload",
        headers=headers,
        files={"file": ("clean.csv", clean_csv, "text/csv")},
    ).json()
    ds_id = ds["id"]

    for test_type, cx, cy in [
        ("spearman_correlation", "dose", "score"),
        ("ols_regression", "dose", "score"),
        ("independent_ttest", "arm", "score"),
        ("chi_square", "arm", "stage"),
    ]:
        r = client.post(
            f"/api/projects/{pid}/experiments/run-stats",
            headers=headers,
            json={"dataset_id": ds_id, "test_type": test_type, "col_x": cx, "col_y": cy},
        )
        assert r.status_code == 200, r.text
        assert r.json()["result"]["p_value"] is not None

    # Upload formula-prefixed CSV and verify sanitized export prefixes leading '='
    formula_csv = b"label,note\nsafe,ok\ndanger,=1+1\n"
    fds = client.post(
        f"/api/projects/{pid}/datasets/upload",
        headers=headers,
        files={"file": ("formula.csv", formula_csv, "text/csv")},
    ).json()
    exp = client.get(f"/api/datasets/{fds['id']}/export?format=csv", headers=headers)
    assert exp.status_code == 200
    assert "'=1+1" in exp.text


def test_critic_revision_loop_and_failed_agent_retry(client: SyncASGITestClient):
    token = _register_and_login(client, "workflow_tester@lab.org", "Workflow Tester")
    headers = {"Authorization": f"Bearer {token}"}
    proj = client.post(
        "/api/projects",
        headers=headers,
        json={
            "title": "Revision Loop & Retry Verification",
            "question": "How do multi-agent critic loops improve scientific hypothesis completeness?",
            "domain": "Machine Learning & AI",
        },
    ).json()
    pid = proj["id"]

    # 1. Simulate Literature Review failure -> verify error capture -> retry succeeds
    with patch("app.agents.graph.search_scientific_literature", side_effect=RuntimeError("Simulated upstream timeout")):
        fail_res = client.post(f"/api/projects/{pid}/run?sync=true", headers=headers, json={})
    assert fail_res.status_code == 200
    wf_fail = fail_res.json()
    assert wf_fail["status"] == "failed"
    assert wf_fail["current_agent"] == "literature_review"
    lit_agent = next(a for a in wf_fail["agents"] if a["agent_key"] == "literature_review")
    assert lit_agent["status"] == "failed"
    assert "Simulated upstream timeout" in (lit_agent["error_message"] or "")

    # 2. Retry from failed agent AND trigger a critic revision on first hypothesis pass
    call_counter = {"hyp": 0}
    from app.agents import graph as agent_graph

    original_gen = agent_graph.generate_structured_output

    def patched_gen(*args, **kwargs):
        sys_p = kwargs.get("system_prompt", "")
        if "Hypothesis Generation Agent" in sys_p:
            call_counter["hyp"] += 1
            if call_counter["hyp"] == 1:
                # Return incomplete hypothesis lacking H0/H1 to trigger Critic revision loop
                return (
                    {
                        "hypotheses": [
                            {
                                "title": "Incomplete Draft Hypothesis",
                                "research_hypothesis": "Draft claim",
                                "null_hypothesis": "",
                                "alternative_hypothesis": "",
                                "scientific_reasoning": "Initial draft",
                                "supporting_evidence": [],
                                "limitations": [],
                            }
                        ]
                    },
                    True,
                    "demo",
                )
        return original_gen(*args, **kwargs)

    mock_lit = {
        "papers": [],
        "errors": [],
        "total_retrieved": 0,
        "unavailable_full_text_count": 0,
    }
    with (
        patch("app.agents.graph.search_scientific_literature", return_value=mock_lit),
        patch("app.agents.graph.generate_structured_output", side_effect=patched_gen),
    ):
        retry_res = client.post(f"/api/projects/{pid}/retry?sync=true", headers=headers, json={})

    assert retry_res.status_code == 200, retry_res.text
    wf_ok = retry_res.json()
    assert wf_ok["status"] == "completed"
    assert wf_ok["revision_count"] == 1
    assert call_counter["hyp"] == 2

