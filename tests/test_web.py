"""网页管理端挂载的回归测试：静态页面可访问，且不遮蔽 API 路由。"""


def test_home_returns_html(env):
    resp = env.client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers.get("content-type", "")
    assert "智能家居控制台" in resp.text


def test_static_assets(env):
    css = env.client.get("/style.css")
    assert css.status_code == 200
    assert "text/css" in css.headers.get("content-type", "")

    js = env.client.get("/app.js")
    assert js.status_code == 200
    assert "text/javascript" in js.headers.get("content-type", "")


def test_health_not_shadowed_by_static(env):
    """挂载静态目录后，/health 仍应命中 API 而非静态文件。"""
    resp = env.client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["code"] == 0


def test_api_not_shadowed_by_static(env):
    """挂载静态目录后，API 前缀仍应正常。"""
    resp = env.client.post(
        "/api/v1/auth/register",
        json={"username": "webreg", "password": "secret123"},
    )
    assert resp.status_code == 200
    assert resp.json()["code"] == 0
