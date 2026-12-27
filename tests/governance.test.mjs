import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFileSync } from "node:child_process";

const ROOT = path.resolve(import.meta.dirname, "..");

test("governance and mirror parity pass", () => {
  const agents = fs.readFileSync(path.join(ROOT, "AGENTS.md"));
  const claude = fs.readFileSync(path.join(ROOT, "CLAUDE.md"));
  const gemini = fs.readFileSync(path.join(ROOT, "GEMINI.md"));
  assert.equal(agents.equals(claude), true);
  assert.equal(agents.equals(gemini), true);
  const readme = fs.readFileSync(path.join(ROOT, "README.md"), "utf8");
  assert.match(readme, /Status.*open-source evaluation harness/);
  assert.match(readme, /Planned, not built yet/);
  const firstScreen = readme.split("\n").slice(0, 25).join("\n");
  assert.match(firstScreen, /Did it get better, worse, or neither/);
  assert.match(firstScreen, /docs\/team-sweep-results\.md/);
  assert.equal(fs.existsSync(path.join(ROOT, "docs", "team-sweep-results.md")), true);
  assert.doesNotMatch(readme, /^## (Release Checklist|Compatibility)/m);
  assert.equal(fs.existsSync(path.join(ROOT, "docs", "release-and-compatibility.md")), true);
  const manifest = JSON.parse(fs.readFileSync(path.join(ROOT, "REPO_MANIFEST.json"), "utf8"));
  assert.equal(manifest.repository.license, "MIT");
  assert.equal(manifest.repository.visibility, "public");
  assert.equal(Array.isArray(manifest.plannedDomains) && manifest.plannedDomains.length >= 1, true);
  // --skip-tests: the outer gate already runs the Python suite; a nested gate must not run it again.
  const out = execFileSync(path.join(ROOT, "bin", "gate"), ["--json", "--skip-tests"], {
    encoding: "utf8",
    input: "",
  });
  const parsed = JSON.parse(out);
  assert.equal(parsed.status, "PASS");
  assert.equal(parsed.exitCode, 0);
});

test("red control: detects mirror parity drift and private IP leakage in fixture copy", () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "oss-ph-red-"));
  try {
    fs.cpSync(ROOT, tmp, {
      recursive: true,
      filter: (src) => !src.includes(`${path.sep}.git`),
    });
    fs.writeFileSync(path.join(tmp, "CLAUDE.md"), "# Drifted mirror\n", "utf8");
    const leakIp = ["192", "168", "1", "42"].join(".");
    fs.writeFileSync(path.join(tmp, "NOTES.md"), `Host ${leakIp}\n`, "utf8");
    let failed = false;
    let parsed = null;
    try {
      execFileSync(path.join(tmp, "bin", "gate"), ["--json", "--skip-tests"], {
        encoding: "utf8",
        input: "",
      });
    } catch (err) {
      failed = true;
      parsed = JSON.parse(err.stdout);
    }
    assert.equal(failed, true);
    assert.equal(parsed.status, "FAIL");
    assert.equal(parsed.findings.includes("mirror_parity_mismatch"), true);
    assert.equal(parsed.findings.some((f) => f.startsWith("rfc1918_ip:")), true);
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});
