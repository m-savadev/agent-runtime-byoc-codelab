"""Deploy, status and delete when agent_resource_name.txt is missing (a dropped Cloud Shell)."""

import sys
from types import SimpleNamespace

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "deploy"))

import common  # noqa: E402
import delete  # noqa: E402
import deploy  # noqa: E402
import status  # noqa: E402

PREFIX = "projects/1/locations/us-central1/reasoningEngines/"


def engine(num: str, display: str = "byoc_weather_agent", created: str = "2026-12-12T00:00:00Z"):
    return SimpleNamespace(
        api_resource=SimpleNamespace(
            name=PREFIX + num,
            display_name=display,
            create_time=created,
            update_time=created,
            spec=SimpleNamespace(container_spec=SimpleNamespace(image_uri="img")),
        )
    )


START_FAILED_MESSAGE = (
    "{'code': 13, 'message': \"The Reasoning Engine failed to start and cannot serve traffic. "
    "When set, the `logs_url` metadata field links to the instance's logs.\"}"
)


class FakeAgentEngines:
    def __init__(self, existing):
        self.existing = list(existing)
        self.calls = []
        self.fail_creates = 0  # how many creates fail like a project's first BYOC deploy
        self.fail_updates = False

    def list(self, config=None):
        return iter(list(self.existing))

    def create(self, config):
        self.calls.append(("create", None))
        if self.fail_creates:
            self.fail_creates -= 1
            leftover = engine(str(800 + len(self.calls)))
            self.existing.append(leftover)
            raise RuntimeError(  # wrapped like a terminal shows it, to prove the match ignores line breaks
                f"Operation {leftover.api_resource.name}/operations/42 failed to create Agent Engine: "
                + START_FAILED_MESSAGE.replace("failed to start and", "failed to start\n and")
            )
        new = engine("999", created="2026-12-12T12:00:00Z")
        self.existing.append(new)
        return new

    def update(self, name, config):
        self.calls.append(("update", name))
        if self.fail_updates:
            raise RuntimeError("Operation failed to update Agent Engine: " + START_FAILED_MESSAGE)
        return engine(name.rsplit("/", 1)[1])

    def get(self, name):
        return next(e for e in self.existing if e.api_resource.name == name)

    def delete(self, name, force):
        self.calls.append(("delete", name))
        self.existing = [e for e in self.existing if e.api_resource.name != name]


@pytest.fixture
def cloud(tmp_path, monkeypatch):
    """A fake project; returns a function that sets which agents already exist."""
    name_file = tmp_path / "agent_resource_name.txt"
    for mod in (common, deploy, delete):
        monkeypatch.setattr(mod, "NAME_FILE", name_file, raising=False)
    for key, value in {
        "PROJECT_ID": "p",
        "LOCATION": "us-central1",
        "REPOSITORY_NAME": "r",
        "IMAGE_NAME": "i",
        "IMAGE_TAG": "t",
        "AGENT_DISPLAY_NAME": "byoc_weather_agent",
        "DEPLOY_RETRY_WAIT": "0",
    }.items():
        monkeypatch.setenv(key, value)
    for mod in (deploy, status, delete):
        monkeypatch.setattr(mod, "load_env", lambda: None)

    def setup(*existing):
        fake = FakeAgentEngines(existing)
        client = SimpleNamespace(agent_engines=fake)
        for mod in (common, deploy, status, delete):
            monkeypatch.setattr(mod, "client", lambda: client, raising=False)
        monkeypatch.setattr(sys, "argv", ["deploy.py"])
        return fake, name_file

    return setup


def test_deploy_creates_when_nothing_exists(cloud):
    fake, name_file = cloud(engine("1", display="someone_elses_agent"))
    deploy.main()
    assert fake.calls == [("create", None)]
    assert name_file.read_text().strip() == PREFIX + "999"


def test_deploy_updates_lost_agent_instead_of_duplicating(cloud):
    fake, name_file = cloud(engine("1", created="2026-12-11T10:00:00Z"), engine("2", created="2026-12-12T01:00:00Z"))
    deploy.main()
    assert fake.calls == [("update", PREFIX + "2")]  # the newest one
    assert name_file.read_text().strip() == PREFIX + "2"


def test_deploy_new_flag_still_creates(cloud, monkeypatch):
    fake, _ = cloud(engine("1"))
    monkeypatch.setattr(sys, "argv", ["deploy.py", "--new"])
    deploy.main()
    assert fake.calls == [("create", None)]


def test_query_and_status_find_lost_agent(cloud, capsys):
    _, name_file = cloud(engine("7"))
    assert common.agent_name() == PREFIX + "7"
    assert name_file.exists()  # saved for next time
    status.main()
    assert PREFIX + "7" in capsys.readouterr().out


def test_no_agent_gives_clear_message(cloud):
    cloud()
    with pytest.raises(SystemExit, match="No agent deployed yet"):
        common.agent_name()


def test_delete_finds_lost_agent(cloud):
    fake, _ = cloud(engine("5"))
    delete.main()
    assert fake.calls == [("delete", PREFIX + "5")]


@pytest.mark.parametrize(
    ("error", "fix_mentions"),
    [
        ("DefaultCredentialsError Your default credentials were not found.", "gcloud auth list"),
        ("RefreshError Reauthentication is needed. Please run gcloud auth login", "gcloud auth list"),
        ("PermissionDenied 403 SERVICE_DISABLED Vertex AI API has not been used in project 589", "01-enable-apis"),
        ("PermissionDenied 403 BILLING_DISABLED This API method requires billing", "billing"),
        ("PermissionDenied 403 Permission 'aiplatform.reasoningEngines.create' denied", "02-registry-and-iam"),
    ],
)
def test_common_errors_get_a_fix(error, fix_mentions):
    assert fix_mentions in common.hint_for(error)


def test_run_turns_known_errors_into_one_line(capsys):
    def boom():
        raise RuntimeError("403 PERMISSION_DENIED: caller lacks permission")

    with pytest.raises(SystemExit) as exit_info:
        common.run(boom)
    assert "Fix:" in str(exit_info.value) and "02-registry-and-iam" in str(exit_info.value)


def test_run_keeps_unknown_errors():
    def boom():
        raise ValueError("something new")

    with pytest.raises(ValueError):
        common.run(boom)


def test_first_deploy_start_failure_is_retried_and_cleaned_up(cloud):
    fake, name_file = cloud()
    fake.fail_creates = 2
    deploy.main()
    assert fake.calls == [
        ("create", None),
        ("delete", PREFIX + "801"),
        ("create", None),
        ("delete", PREFIX + "803"),
        ("create", None),
    ]
    assert name_file.read_text().strip() == PREFIX + "999"
    assert [e.api_resource.name for e in fake.existing] == [PREFIX + "999"]


def test_start_failure_gives_up_after_the_last_retry(cloud, monkeypatch):
    fake, _ = cloud()
    fake.fail_creates = 5
    monkeypatch.setenv("DEPLOY_RETRIES", "2")
    with pytest.raises(RuntimeError, match="failed to start"):
        deploy.main()
    assert [c for c in fake.calls if c[0] == "create"] == [("create", None)] * 2


def test_other_create_errors_are_not_retried(cloud):
    fake, _ = cloud()

    def boom(config):
        fake.calls.append(("create", None))
        raise RuntimeError("400 INVALID_ARGUMENT: bad image")

    fake.create = boom
    with pytest.raises(RuntimeError, match="bad image"):
        deploy.main()
    assert fake.calls == [("create", None)]


def test_broken_agent_found_by_name_is_replaced(cloud):
    fake, name_file = cloud(engine("801"))
    fake.fail_updates = True
    deploy.main()
    assert fake.calls == [("update", PREFIX + "801"), ("create", None)]
    assert name_file.read_text().strip() == PREFIX + "999"


def test_saved_agent_update_failure_is_not_hidden(cloud):
    fake, name_file = cloud(engine("7"))
    name_file.write_text(PREFIX + "7\n")
    fake.fail_updates = True
    with pytest.raises(RuntimeError, match="failed to start"):
        deploy.main()
    assert fake.calls == [("update", PREFIX + "7")]


def test_delete_removes_leftovers_too(cloud):
    fake, name_file = cloud(engine("1", created="2026-12-12T09:00:00Z"), engine("2", created="2026-12-12T10:00:00Z"))
    name_file.write_text(PREFIX + "1\n")
    delete.main()
    assert fake.calls == [("delete", PREFIX + "1"), ("delete", PREFIX + "2")]
    assert not name_file.exists()


def test_start_failure_hint():
    assert "make deploy again" in common.hint_for("RuntimeError " + START_FAILED_MESSAGE)
