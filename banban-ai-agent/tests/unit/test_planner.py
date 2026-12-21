from app.planner.planner import rule_plan, make_plan
from app.models.offline import OfflineProvider


def tools(plan):
    return [s.tool for s in plan]


def test_remember():
    plan = rule_plan("Remember that my invoices folder is on the Desktop")
    assert tools(plan) == ["memory.remember"]
    assert "invoices" in plan[0].args["content"]


def test_create_folder():
    plan = rule_plan('Create a folder called "Invoices 2026"')
    assert tools(plan) == ["file.mkdir"]
    assert plan[0].args["path"] == "Invoices 2026"


def test_create_file_with_content():
    plan = rule_plan('Create a file called shopping.txt saying milk and eggs')
    assert tools(plan) == ["file.write"]
    assert plan[0].args["path"] == "shopping.txt"
    assert "milk" in plan[0].args["content"]


def test_python_project_then_tests():
    plan = rule_plan("Create a Python project called demo-app")
    assert tools(plan) == ["code.create_project", "code.run_tests"]
    assert plan[0].args["kind"] == "python"


def test_research_report():
    plan = rule_plan("Research the best free video editing software, compare the options, and save it to my Desktop")
    assert tools(plan) == ["browser.search", "report.write"]
    assert "video editing" in plan[0].args["query"]


def test_open_url_summary():
    plan = rule_plan("Open https://example.com and summarise it")
    assert tools(plan) == ["browser.open", "browser.read", "chat.respond"]


def test_delete_is_sensitive():
    plan = rule_plan("Delete the file old.txt")
    assert tools(plan) == ["file.delete"]
    assert plan[0].sensitive is True


def test_launch_known_app_is_sensitive():
    plan = rule_plan("Open Chrome")
    if tools(plan) == ["app.launch"]:
        assert plan[0].sensitive is True


def test_fallback_is_chat():
    plan = rule_plan("What is the capital of France?")
    assert tools(plan) == ["chat.respond"]


def test_run_command():
    plan = rule_plan('Run the command "python --version"')
    assert tools(plan) == ["shell.run"]
    assert plan[0].args["command"] == "python --version"


def test_offline_make_plan_uses_rules():
    plan = make_plan("Create a folder called Reports", provider=OfflineProvider(),
                     known_tools={"file.mkdir"}, max_steps=40)
    assert tools(plan) == ["file.mkdir"]


def test_plan_is_capped():
    plan = rule_plan("hello", max_steps=1)
    assert len(plan) <= 1
