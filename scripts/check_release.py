"""Install the built artifact in an isolated directory and load the bundled studio."""

import hashlib
import json
import os
import subprocess
import tempfile
from email.parser import BytesParser
from importlib.metadata import distributions
from pathlib import Path
from zipfile import ZipFile

wheel = Path("dist/feedback_garden-0.2.0-py3-none-any.whl").resolve(strict=True)
license_files = ["LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.txt"]
with ZipFile(wheel) as archive:
    assert archive.testzip() is None
    (metadata_path,) = [
        p for p in archive.namelist() if p.endswith(".dist-info/METADATA")
    ]
    metadata = BytesParser().parsebytes(archive.read(metadata_path))
    assert metadata["License-Expression"] == "Apache-2.0"
    assert sorted(metadata.get_all("License-File")) == license_files
    for filename in license_files:
        source = Path(filename).read_bytes()
        assert (
            archive.read(
                metadata_path.removesuffix("METADATA") + "licenses/" + filename
            )
            == source
        )
    apache = Path("LICENSE").read_bytes().replace(b"\r\n", b"\n")
    assert (
        hashlib.sha256(apache).hexdigest()
        == "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
    )
    notices = Path("THIRD_PARTY_NOTICES.txt").read_text(encoding="utf8")
    assert (
        archive.read("feedback_garden/studio/THIRD_PARTY_NOTICES.txt").decode()
        == notices
    )
    assert (
        Path("frontend/feather.LICENSE").read_text(encoding="utf8").strip() in notices
    )
    packages = json.loads(Path("frontend/package-lock.json").read_text())["packages"]
    for name in ("lucide-react", "react", "react-dom", "scheduler", "vite"):
        key = "node_modules/" + name
        entry = packages[key]
        heading = f"{name} {entry['version']} ({entry['license']})"
        license_path = Path(
            "frontend", key, "LICENSE.md" if name == "vite" else "LICENSE"
        )
        terms = (
            license_path.read_text(encoding="utf8")
            .split("# Licenses of bundled dependencies")[0]
            .strip()
        )
        section = notices.split(heading, 1)[1].split(
            "----------------------------------------", 1
        )[0]
        assert terms in section, name

with tempfile.TemporaryDirectory() as name:
    path = Path(name)
    env = os.environ.copy()
    for k in ["GARDEN_DB", "GARDEN_UI", "PYTHONPATH", "VIRTUAL_ENV"]:
        env.pop(k, None)

    def run(*args):
        result = subprocess.run(args, cwd=path, env=env, text=True, capture_output=True)
        if result.returncode:
            raise RuntimeError(result.stderr)
        return result.stdout

    run("uv", "venv", "--python", "3.12", ".venv")
    scripts = path / ".venv" / ("Scripts" if os.name == "nt" else "bin")
    python = scripts / ("python.exe" if os.name == "nt" else "python")
    garden = scripts / ("garden.exe" if os.name == "nt" else "garden")
    lock = Path("docs/runtime-requirements.txt").resolve()
    run("uv", "pip", "install", "--python", python, "-r", lock, wheel)
    run("uv", "pip", "check", "--python", python)
    run(garden, "init")
    record = json.loads(run(garden, "demo", "--economy"))
    assert record["status"] == "succeeded" and record["last"]["credits"] >= 0
    run(garden, "verify")
    info = json.loads(
        run(
            python,
            "-I",
            "-c",
            """
import json,threading,time,urllib.request,re,platform
from importlib.metadata import distribution
from pathlib import Path
import uvicorn,feedback_garden
from feedback_garden.api import create_app
assert Path(feedback_garden.__file__).is_relative_to(Path.cwd())
server=uvicorn.Server(uvicorn.Config(create_app(),host="127.0.0.1",port=0,log_level="error"))
thread=threading.Thread(target=server.run,daemon=True)
thread.start()
for i in range(200):
    if server.started:break
    time.sleep(.05)
assert server.started
def get(resource):
    with urllib.request.urlopen("http://127.0.0.1:"+str(server.servers[0].sockets[0].getsockname()[1])+resource,timeout=10) as r:
        return r.read()
html=get("/").decode()
assets=re.findall('"/assets/[^"]+"',html)
assert len(assets)>=2 and all(get(x.strip('"')) for x in assets)
assert json.loads(get("/readyz"))["ok"]
dist=distribution("feedback-garden")
assert dist.metadata["License-Expression"]=="Apache-2.0"
assert get("/THIRD_PARTY_NOTICES.txt")==dist.read_text("licenses/THIRD_PARTY_NOTICES.txt").encode()
assert len(json.loads(get("/api/v1/experiments"))["jobs"])==1
server.should_exit=True
thread.join(5)
print(json.dumps({"python":platform.python_version(),"assets":assets,"health":True}))
""",
        )
    )
    info["wheel"] = wheel.name
    info["license"] = metadata["License-Expression"]
    info["licenseFiles"] = license_files
    info["sha256"] = hashlib.sha256(wheel.read_bytes()).hexdigest()
    info["demoTick"] = record["tick"]
    info["versions"] = json.loads(
        run("uv", "pip", "list", "--python", python, "--format", "json")
    )
    Path("docs/install-evidence.json").write_text(json.dumps(info, indent=2))
    print("Isolated install passed", info["sha256"])
versions = {d["name"].lower().replace("_", "-") for d in info["versions"]}
licenses = []
for d in distributions():
    key = d.name.lower().replace("_", "-")
    if key in versions:
        licenses.append(
            [
                d.name,
                d.version,
                d.metadata.get("License-Expression")
                or (d.metadata.get("License") or "").splitlines()[:1]
                or [
                    x
                    for x in d.metadata.get_all("Classifier", [])
                    if x.startswith("License")
                ],
                [str(x) for x in d.files or [] if "license" in str(x).lower()],
            ]
        )
front = json.loads(Path("frontend/package-lock.json").read_text())["packages"]
Path("docs/licenses.json").write_text(
    json.dumps(
        {
            "python": sorted(licenses),
            "npm": [
                [k, v.get("version"), v.get("license"), v.get("dev", False)]
                for k, v in front.items()
                if k
            ],
        },
        indent=2,
    )
)
