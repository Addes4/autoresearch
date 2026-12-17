"""One disposable Modal worker per batch. Use tools/lean_check.py to submit."""

from pathlib import Path

import modal


app = modal.App("autoresearch-lean")
lean_url = "https://github.com/leanprover/lean4/releases/download/v4.36.0/lean-4.36.0-linux.tar.zst"
lean_sha = "2b7ab1ed8b92d2e6abfaf41344823b510064dbc9c0260cac73eb496ab2dea6eb"
mathlib_rev = "fc4f59e577feb1a4956671bc04ac18aaaf8cd842"

# Only image construction needs the network. The pinned mathlib checkout
# supplies its own dependency manifest and cached compiled imports.
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ca-certificates", "git", "curl", "zstd", "build-essential", "libgmp-dev")
    .run_commands(
        f"curl -fsSL --retry 3 --retry-delay 15 {lean_url} -o /opt/lean.tar.zst",
        f"echo '{lean_sha}  /opt/lean.tar.zst' | sha256sum -c -",
        "mkdir /opt/lean",
        "tar --zstd -xf /opt/lean.tar.zst --strip-components=1 -C /opt/lean",
        "rm /opt/lean.tar.zst",
    )
    .env({
        "PATH": "/opt/lean/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        "LEAN_NUM_THREADS": "1",
        "GIT_TERMINAL_PROMPT": "0",
    })
    .run_commands(
        "git clone --depth 1 --branch v4.36.0 https://github.com/leanprover-community/mathlib4.git /opt/mathlib",
        f'test "$(git -C /opt/mathlib rev-parse HEAD)" = "{mathlib_rev}"',
    )
    .workdir("/opt/mathlib")
    .run_commands(
        "lake exe cache get Mathlib.Basic.Real.Basic Mathlib.Tactic.Linarith "
        "Mathlib.Tactic.NormNum.Prime Mathlib.Tactic.Ring",
        "lake env printenv LEAN_PATH > /opt/lean-path",
    )
    .add_local_file(Path(__file__).with_name("Check.lean"), "/opt/Check.lean")
)


@app.function(
    image=image,
    block_network=True,
    restrict_modal_access=True,
    single_use_containers=True,
    max_containers=1,
    cpu=(1, 2),
    memory=(3072, 6144),
    timeout=120,
    retries=0,
)
def check(payload: str) -> str:
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "requests.json").write_text(payload, encoding="utf-8")
        env = {
            "LEAN_PATH": Path("/opt/lean-path").read_text().strip(),
            "LEAN_NUM_THREADS": "1",
            "PATH": "/opt/lean/bin:/usr/bin:/bin",
            "HOME": directory,
        }
        # Don't echo source excerpts or trace output into provider logs.
        with tempfile.TemporaryFile() as log:
            result = subprocess.run(
                ["/opt/lean/bin/lean", "-j1", "/opt/Check.lean"],
                cwd=root, env=env, timeout=90, stdout=log, stderr=log,
            )
            if result.returncode or log.tell():
                raise RuntimeError("Lean worker failed or emitted unexpected diagnostics")
        response = root / "results.json"
        if response.stat().st_size > 65536:
            raise RuntimeError("oversized Lean response")
        return response.read_text(encoding="utf-8")


@app.local_entrypoint()
def run(request: str) -> str:
    with Path(request).open("rb") as stream:
        data = stream.read(98305)
    if len(data) > 98304:
        raise ValueError("oversized batch")
    return check.remote(data.decode("utf-8"))
