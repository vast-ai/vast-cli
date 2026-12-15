"""--login on template create/update must send the credential, or fail loudly."""
import pytest

from vastai.api.client import redact_body
from vastai.api.offers import parse_docker_login, template_fields_from_flags


def test_login_is_split_into_user_pass_and_registry():
    assert parse_docker_login("-u bob -p secret ghcr.io") == {
        "docker_login_user": "bob",
        "docker_login_pass": "secret",
        "docker_login_repo": "ghcr.io",
    }


def test_registry_defaults_to_docker_hub():
    assert parse_docker_login("-u bob -p secret")["docker_login_repo"] == "docker.io"


def test_long_flags_and_quoted_passwords_parse():
    parsed = parse_docker_login("--username bob --password 'a b -p c' ghcr.io")
    assert parsed["docker_login_user"] == "bob"
    assert parsed["docker_login_pass"] == "a b -p c"


@pytest.mark.parametrize("bad", [
    "-u bob ghcr.io",
    "-p secret ghcr.io",
    "-u bob -p",
    "bob:secret",
    "-u bob -p secret ghcr.io extra",
    "-u bob -p secret --password-stdin",
    "-u bob -p -u alice",
    "-u bob -p --password=secret ghcr.io",
    "--password=secret ghcr.io",
    "-u bob -p secret ''",
])
def test_a_malformed_login_raises_rather_than_sending_a_partial_credential(bad):
    with pytest.raises(ValueError):
        parse_docker_login(bad)


def test_a_dash_leading_password_goes_through_the_inline_form():
    parsed = parse_docker_login("--username=bob --password=-dashy ghcr.io")
    assert parsed["docker_login_pass"] == "-dashy"
    assert parsed["docker_login_repo"] == "ghcr.io"


def test_a_rejected_login_does_not_echo_the_credential():
    with pytest.raises(ValueError) as refused:
        parse_docker_login("-u bob -p supersecret -alsosecret")
    assert "secret" not in str(refused.value)


def test_template_fields_carry_the_credential():
    fields = template_fields_from_flags(login="-u bob -p secret ghcr.io", ssh=True)
    assert fields["docker_login_user"] == "bob"
    assert fields["docker_login_pass"] == "secret"
    assert fields["docker_login_repo"] == "ghcr.io"


def test_no_login_sends_no_registry_fields():
    fields = template_fields_from_flags(ssh=True)
    assert fields["docker_login_repo"] is None
    assert "docker_login_pass" not in fields


@pytest.mark.parametrize("sequence", [list, tuple])
def test_a_nested_password_is_masked_too(sequence):
    body = redact_body({"request_body": {"template": sequence([{"docker_login_pass": "secret"}])}})
    assert body["request_body"]["template"][0]["docker_login_pass"] == "<redacted>"


def test_explain_output_masks_the_password():
    body = redact_body({"name": "t", "docker_login_user": "bob", "docker_login_pass": "secret"})
    assert body["docker_login_pass"] == "<redacted>"
    assert body["docker_login_user"] == "bob"
    assert body["name"] == "t"
