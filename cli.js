#!/usr/bin/env node
"use strict";

const { spawnSync } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");

const PKG_ROOT = __dirname;
const FREE_HOME = path.join(os.homedir(), ".free_harness");
const VENV_DIR = process.env.FREE_HARNESS_VENV || path.join(FREE_HOME, "venv");
const REQUIREMENTS = path.join(PKG_ROOT, "requirements.txt");
const ENTRY = path.join(PKG_ROOT, "harness.py");

function fail(msg) {
  console.error(`free!!!: ${msg}`);
  process.exit(1);
}

function venvPython() {
  return process.platform === "win32"
    ? path.join(VENV_DIR, "Scripts", "python.exe")
    : path.join(VENV_DIR, "bin", "python");
}

function findPython() {
  for (const cmd of ["python3", "python"]) {
    const r = spawnSync(cmd, ["--version"], { stdio: "ignore" });
    if (r.status === 0) return cmd;
  }
  return null;
}

function markerPath() {
  return path.join(VENV_DIR, ".free-deps-ok");
}

function depsUpToDate() {
  const marker = markerPath();
  if (!fs.existsSync(marker) || !fs.existsSync(REQUIREMENTS)) return false;
  return fs.statSync(marker).mtimeMs >= fs.statSync(REQUIREMENTS).mtimeMs;
}

function ensureVenv(python) {
  if (fs.existsSync(venvPython())) return true;
  console.log("free!!!: Python sanal ortami hazirlaniyor (~/.free_harness/venv)...");
  const r = spawnSync(python, ["-m", "venv", VENV_DIR], { stdio: "inherit" });
  if (r.status !== 0 || !fs.existsSync(venvPython())) {
    console.error("free!!!: venv olusturulamadi, sistem Python'u denenecek.");
    return false;
  }
  return true;
}

function pipInstall(python, target) {
  const args = ["-m", "pip", "install", "-q", "-r", REQUIREMENTS];
  if (target === "user") args.push("--user");
  const r = spawnSync(python, args, { stdio: "inherit" });
  if (r.status !== 0) fail("bagimliliklar kurulamadi (pip install basarisiz).");
}

function ensureDeps(python, useVenv) {
  if (depsUpToDate()) return useVenv ? venvPython() : python;
  if (useVenv) {
    pipInstall(venvPython(), "venv");
  } else {
    const probe = spawnSync(python, ["-c", "import requests"], { stdio: "ignore" });
    if (probe.status !== 0) {
      console.log("free!!!: bagimliliklar kuruluyor (pip --user)...");
      pipInstall(python, "user");
    }
  }
  fs.mkdirSync(VENV_DIR, { recursive: true });
  fs.writeFileSync(markerPath(), new Date().toISOString());
  return useVenv ? venvPython() : python;
}

function main() {
  const argv = process.argv.slice(2);
  const refresh = argv.includes("--refresh");
  const passthrough = argv.filter((a) => a !== "--refresh");

  const python = findPython();
  if (!python) fail("python3 bulunamadi. Once Python 3.9+ kur: https://python.org");

  if (refresh && fs.existsSync(markerPath())) fs.rmSync(markerPath());

  const useVenv = ensureVenv(python);
  const runner = ensureDeps(python, useVenv);

  const r = spawnSync(runner, [ENTRY, ...passthrough], {
    stdio: "inherit",
    cwd: process.cwd(),
  });
  process.exit(r.status == null ? 1 : r.status);
}

main();
