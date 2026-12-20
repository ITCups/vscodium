#!/usr/bin/env python3
"""Headless private-desktop Electron verification for Project Multiplexer compositor & unit tests.

Runs on Windows inside an isolated Win32 private desktop (CreateDesktopW) and kill-on-close Job
object with CREATE_NO_WINDOW so zero terminal or browser windows appear on the user's desktop.

Verifies:
  1. Compiled electron-main unit suite (`multiplexerOverlay.test.js`).
  2. Real Electron `BrowserWindow` + production `MultiplexerWindow` + `WebContentsTransitionCover`
     in the exact 3-tile split geometry (A top-left, B bottom-left, C full-height right) via
     `PrintWindow(PW_RENDERFULLCONTENT)` pixel assertions across A->C, C->A, and B->C transitions.
  3. Optional compiled renderer unit suite (`tileWorkbenchLayout.test.js`) via VS Code's Electron
     unit runner inside the same private-desktop isolation.
"""

from __future__ import annotations

import argparse
import ctypes as c
from ctypes import wintypes as w
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_VSCODE_DIR = REPO_ROOT / "vscode"
ELECTRON_CANDIDATES = (
    REPO_ROOT / "_review" / "multiplexer-native-proof" / "electron" / "electron.exe",
    DEFAULT_VSCODE_DIR / ".build" / "electron" / "VSCodium - Insiders.exe",
    DEFAULT_VSCODE_DIR / ".build" / "electron" / "electron.exe",
)
HARNESS_MJS = Path(__file__).resolve().with_suffix(".mjs")

# Expected RGB colors from verify_multiplexer_compositor.mjs
COLOR_SIDEBAR_A = (34, 51, 102)   # #223366
COLOR_SIDEBAR_B = (34, 102, 51)   # #226633
COLOR_SIDEBAR_C = (102, 34, 102)  # #662266
COLOR_TILE_A_LEFT = (204, 34, 34)  # #cc2222
COLOR_TILE_B_LEFT = (34, 170, 34)  # #22aa22
COLOR_TILE_C_LEFT = (34, 34, 204)  # #2222cc
COLOR_TILE_RIGHT = (85, 51, 136)   # #553388

# Sample points in 1000x700 layout (sidebar x=0..240, A=(240,36,380,332), B=(240,368,380,332), C=(620,36,380,664))
SAMPLE_POINTS = {
    "sidebar": (120, 200),
    "A_left": (330, 200),
    "A_right": (520, 200),
    "B_left": (330, 540),
    "B_right": (520, 540),
    "C_top_left": (710, 200),
    "C_top_right": (900, 200),
    "C_bottom_left": (710, 580),
    "C_bottom_right": (900, 580),
}

EXPECTED_STAGE_COLORS = {
    "0_steady_A": {
        "sidebar": COLOR_SIDEBAR_A,
        "A_left": COLOR_TILE_A_LEFT, "A_right": COLOR_TILE_RIGHT,
        "B_left": COLOR_TILE_B_LEFT, "B_right": COLOR_TILE_RIGHT,
        "C_top_left": COLOR_TILE_C_LEFT, "C_top_right": COLOR_TILE_RIGHT,
        "C_bottom_left": COLOR_TILE_C_LEFT, "C_bottom_right": COLOR_TILE_RIGHT,
    },
    "1_A_to_C_expanding_mid": {
        "sidebar": COLOR_SIDEBAR_A,
        "A_left": COLOR_TILE_A_LEFT, "A_right": COLOR_TILE_RIGHT,
        "B_left": COLOR_TILE_B_LEFT, "B_right": COLOR_TILE_RIGHT,
        "C_top_left": COLOR_TILE_C_LEFT, "C_top_right": COLOR_TILE_RIGHT,
        "C_bottom_left": COLOR_TILE_C_LEFT, "C_bottom_right": COLOR_TILE_RIGHT,
    },
    "2_A_to_C_shrinking_mid": {
        "sidebar": COLOR_SIDEBAR_C,
        "A_left": COLOR_TILE_A_LEFT, "A_right": COLOR_TILE_RIGHT,
        "B_left": COLOR_TILE_B_LEFT, "B_right": COLOR_TILE_RIGHT,
        "C_top_left": COLOR_TILE_C_LEFT, "C_top_right": COLOR_TILE_RIGHT,
        "C_bottom_left": COLOR_TILE_C_LEFT, "C_bottom_right": COLOR_TILE_RIGHT,
    },
    "3_steady_C": {
        "sidebar": COLOR_SIDEBAR_C,
        "A_left": COLOR_TILE_A_LEFT, "A_right": COLOR_TILE_RIGHT,
        "B_left": COLOR_TILE_B_LEFT, "B_right": COLOR_TILE_RIGHT,
        "C_top_left": COLOR_TILE_C_LEFT, "C_top_right": COLOR_TILE_RIGHT,
        "C_bottom_left": COLOR_TILE_C_LEFT, "C_bottom_right": COLOR_TILE_RIGHT,
    },
    "4_C_to_A_expanding_mid": {
        "sidebar": COLOR_SIDEBAR_C,
        "A_left": COLOR_TILE_A_LEFT, "A_right": COLOR_TILE_RIGHT,
        "B_left": COLOR_TILE_B_LEFT, "B_right": COLOR_TILE_RIGHT,
        "C_top_left": COLOR_TILE_C_LEFT, "C_top_right": COLOR_TILE_RIGHT,
        "C_bottom_left": COLOR_TILE_C_LEFT, "C_bottom_right": COLOR_TILE_RIGHT,
    },
    "5_steady_B": {
        "sidebar": COLOR_SIDEBAR_B,
        "A_left": COLOR_TILE_A_LEFT, "A_right": COLOR_TILE_RIGHT,
        "B_left": COLOR_TILE_B_LEFT, "B_right": COLOR_TILE_RIGHT,
        "C_top_left": COLOR_TILE_C_LEFT, "C_top_right": COLOR_TILE_RIGHT,
        "C_bottom_left": COLOR_TILE_C_LEFT, "C_bottom_right": COLOR_TILE_RIGHT,
    },
    "6_B_to_C_expanding_mid": {
        "sidebar": COLOR_SIDEBAR_B,
        "A_left": COLOR_TILE_A_LEFT, "A_right": COLOR_TILE_RIGHT,
        "B_left": COLOR_TILE_B_LEFT, "B_right": COLOR_TILE_RIGHT,
        "C_top_left": COLOR_TILE_C_LEFT, "C_top_right": COLOR_TILE_RIGHT,
        "C_bottom_left": COLOR_TILE_C_LEFT, "C_bottom_right": COLOR_TILE_RIGHT,
    },
    "7_B_to_C_shrinking_mid": {
        "sidebar": COLOR_SIDEBAR_C,
        "A_left": COLOR_TILE_A_LEFT, "A_right": COLOR_TILE_RIGHT,
        "B_left": COLOR_TILE_B_LEFT, "B_right": COLOR_TILE_RIGHT,
        "C_top_left": COLOR_TILE_C_LEFT, "C_top_right": COLOR_TILE_RIGHT,
        "C_bottom_left": COLOR_TILE_C_LEFT, "C_bottom_right": COLOR_TILE_RIGHT,
    },
}


class Startup(c.Structure):
    _fields_ = [
        ("cb", w.DWORD), ("reserved", w.LPWSTR), ("desktop", w.LPWSTR), ("title", w.LPWSTR),
        ("x", w.DWORD), ("y", w.DWORD), ("cx", w.DWORD), ("cy", w.DWORD),
        ("charsx", w.DWORD), ("charsy", w.DWORD), ("fill", w.DWORD), ("flags", w.DWORD),
        ("show", w.WORD), ("reserved2", w.WORD), ("reserved_ptr", c.c_void_p),
        ("stdin", w.HANDLE), ("stdout", w.HANDLE), ("stderr", w.HANDLE),
    ]


class Process(c.Structure):
    _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]


class BasicLimits(c.Structure):
    _fields_ = [
        ("process_time", c.c_int64), ("job_time", c.c_int64), ("flags", w.DWORD),
        ("min_working_set", c.c_size_t), ("max_working_set", c.c_size_t),
        ("active_processes", w.DWORD), ("affinity", c.c_size_t),
        ("priority", w.DWORD), ("scheduling", w.DWORD),
    ]


class IoCounters(c.Structure):
    _fields_ = [(n, c.c_uint64) for n in ("read_ops", "write_ops", "other_ops", "read_bytes", "write_bytes", "other_bytes")]


class ExtendedLimits(c.Structure):
    _fields_ = [
        ("basic", BasicLimits), ("io", IoCounters),
        ("process_memory", c.c_size_t), ("job_memory", c.c_size_t),
        ("peak_process_memory", c.c_size_t), ("peak_job_memory", c.c_size_t),
    ]


class BITMAPINFOHEADER(c.Structure):
    _fields_ = [
        ("biSize", w.DWORD), ("biWidth", w.LONG), ("biHeight", w.LONG),
        ("biPlanes", w.WORD), ("biBitCount", w.WORD), ("biCompression", w.DWORD),
        ("biSizeImage", w.DWORD), ("biXPelsPerMeter", w.LONG), ("biYPelsPerMeter", w.LONG),
        ("biClrUsed", w.DWORD), ("biClrImportant", w.DWORD),
    ]


def checked(ok: int) -> int:
    if not ok:
        raise c.WinError(c.get_last_error())
    return ok


def init_win32():
    kernel = c.WinDLL("kernel32", use_last_error=True)
    user = c.WinDLL("user32", use_last_error=True)
    gdi = c.WinDLL("gdi32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [c.c_void_p, w.LPCWSTR]; kernel.CreateJobObjectW.restype = w.HANDLE
    kernel.SetInformationJobObject.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD]; kernel.SetInformationJobObject.restype = w.BOOL
    kernel.CreateProcessW.argtypes = [w.LPCWSTR, w.LPWSTR, c.c_void_p, c.c_void_p, w.BOOL, w.DWORD, c.c_void_p, w.LPCWSTR, c.POINTER(Startup), c.POINTER(Process)]; kernel.CreateProcessW.restype = w.BOOL
    kernel.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]; kernel.AssignProcessToJobObject.restype = w.BOOL
    kernel.ResumeThread.argtypes = [w.HANDLE]; kernel.ResumeThread.restype = w.DWORD
    kernel.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]; kernel.WaitForSingleObject.restype = w.DWORD
    kernel.GetExitCodeProcess.argtypes = [w.HANDLE, c.POINTER(w.DWORD)]; kernel.GetExitCodeProcess.restype = w.BOOL
    kernel.TerminateJobObject.argtypes = [w.HANDLE, w.UINT]; kernel.TerminateJobObject.restype = w.BOOL
    kernel.TerminateProcess.argtypes = [w.HANDLE, w.UINT]; kernel.TerminateProcess.restype = w.BOOL
    kernel.CloseHandle.argtypes = [w.HANDLE]; kernel.CloseHandle.restype = w.BOOL
    user.CreateDesktopW.argtypes = [w.LPCWSTR, c.c_void_p, c.c_void_p, w.DWORD, w.DWORD, c.c_void_p]; user.CreateDesktopW.restype = w.HANDLE
    user.SetThreadDesktop.argtypes = [w.HANDLE]; user.SetThreadDesktop.restype = w.BOOL
    user.CloseDesktop.argtypes = [w.HANDLE]; user.CloseDesktop.restype = w.BOOL
    user.GetWindowRect.argtypes = [w.HWND, c.POINTER(w.RECT)]; user.GetWindowRect.restype = w.BOOL
    user.GetWindowDC.argtypes = [w.HWND]; user.GetWindowDC.restype = w.HDC
    user.ReleaseDC.argtypes = [w.HWND, w.HDC]; user.ReleaseDC.restype = c.c_int
    user.PrintWindow.argtypes = [w.HWND, w.HDC, w.UINT]; user.PrintWindow.restype = w.BOOL
    gdi.CreateCompatibleDC.argtypes = [w.HDC]; gdi.CreateCompatibleDC.restype = w.HDC
    gdi.CreateCompatibleBitmap.argtypes = [w.HDC, c.c_int, c.c_int]; gdi.CreateCompatibleBitmap.restype = w.HBITMAP
    gdi.SelectObject.argtypes = [w.HDC, w.HGDIOBJ]; gdi.SelectObject.restype = w.HGDIOBJ
    gdi.GetDIBits.argtypes = [w.HDC, w.HBITMAP, w.UINT, w.UINT, c.c_void_p, c.c_void_p, w.UINT]; gdi.GetDIBits.restype = c.c_int
    gdi.DeleteObject.argtypes = [w.HGDIOBJ]; gdi.DeleteObject.restype = w.BOOL
    gdi.DeleteDC.argtypes = [w.HDC]; gdi.DeleteDC.restype = w.BOOL
    return kernel, user, gdi


def resolve_electron(explicit: str | None) -> Path:
    if explicit:
        p = Path(explicit).resolve(strict=True)
        return p
    for cand in ELECTRON_CANDIDATES:
        if cand.is_file():
            return cand.resolve()
    raise FileNotFoundError(
        "No Electron executable found; pass --electron <path> or build vscode/.build/electron."
    )


def sample_bgra(raw: bytes, width: int, height: int, x: int, y: int) -> tuple[int, int, int]:
    sx = max(0, min(x, width - 1))
    sy = max(0, min(y, height - 1))
    off = (sy * width + sx) * 4
    return (raw[off + 2], raw[off + 1], raw[off])


def capture_hwnd(user, gdi, hwnd: int, save_png: Path | None) -> dict[str, tuple[int, int, int]] | None:
    rect = w.RECT()
    user.GetWindowRect(hwnd, c.byref(rect))
    width, height = rect.right - rect.left, rect.bottom - rect.top
    if width <= 0 or height <= 0:
        return None
    hdc_win = user.GetWindowDC(hwnd)
    hdc_mem = gdi.CreateCompatibleDC(hdc_win)
    hbmp = gdi.CreateCompatibleBitmap(hdc_win, width, height)
    old = gdi.SelectObject(hdc_mem, hbmp)
    user.PrintWindow(hwnd, hdc_mem, 2)  # PW_RENDERFULLCONTENT
    bmi = BITMAPINFOHEADER(
        biSize=c.sizeof(BITMAPINFOHEADER), biWidth=width, biHeight=-height,
        biPlanes=1, biBitCount=32, biCompression=0,
    )
    buf = (c.c_ubyte * (width * height * 4))()
    gdi.GetDIBits(hdc_mem, hbmp, 0, height, buf, c.byref(bmi), 0)
    gdi.SelectObject(hdc_mem, old)
    gdi.DeleteObject(hbmp)
    gdi.DeleteDC(hdc_mem)
    user.ReleaseDC(hwnd, hdc_win)
    raw = bytes(buf)
    if save_png is not None:
        try:
            from PIL import Image  # optional; only needed when --keep-artifacts saves PNGs
            Image.frombuffer("RGBA", (width, height), raw, "raw", "BGRA", 0, 1).save(save_png)
        except ImportError:
            pass
    return {name: sample_bgra(raw, width, height, x, y) for name, (x, y) in SAMPLE_POINTS.items()}


def run_compositor_suite(electron: Path, vscode_dir: Path, run_dir: Path, save_pngs: bool, timeout_ms: int) -> tuple[dict, dict]:
    for stale_name in ("stage.txt", "hwnd.txt", "verify_report.json"):
        stale = run_dir / stale_name
        if stale.exists():
            stale.unlink()
    for stale_ack in run_dir.glob("ack_*.txt"):
        stale_ack.unlink()
    kernel, user, gdi = init_win32()
    env_backup = {k: os.environ.get(k) for k in ("ELECTRON_RUN_AS_NODE", "MULTIPLEXER_VERIFY_OUT_DIR", "MULTIPLEXER_VERIFY_VSCODE_DIR")}
    os.environ.pop("ELECTRON_RUN_AS_NODE", None)
    os.environ["MULTIPLEXER_VERIFY_OUT_DIR"] = str(run_dir)
    os.environ["MULTIPLEXER_VERIFY_VSCODE_DIR"] = str(vscode_dir)

    job = checked(kernel.CreateJobObjectW(None, None))
    desktop = None
    proc = Process()
    assigned = False
    captures: dict[str, dict[str, tuple[int, int, int]]] = {}
    try:
        desktop_name = "MultiplexerVerify_" + uuid.uuid4().hex
        desktop = checked(user.CreateDesktopW(desktop_name, None, None, 0, 0x000F01FF, None))
        limits = ExtendedLimits()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        checked(kernel.SetInformationJobObject(job, 9, c.byref(limits), c.sizeof(limits)))
        startup = Startup(cb=c.sizeof(Startup), flags=1, show=0, desktop=desktop_name)
        argv = [str(electron), str(HARNESS_MJS), "--disable-gpu"]
        cmd = c.create_unicode_buffer(subprocess.list2cmdline(argv))
        checked(kernel.CreateProcessW(str(electron), cmd, None, None, False, 0x08000004, None, str(run_dir), c.byref(startup), c.byref(proc)))
        checked(kernel.AssignProcessToJobObject(job, proc.process))
        assigned = True
        kernel.ResumeThread(proc.thread)

        stop_evt = threading.Event()

        def watcher() -> None:
            user.SetThreadDesktop(desktop)
            seen: set[str] = set()
            hwnd: int | None = None
            deadline = time.time() + (timeout_ms / 1000.0)
            while not stop_evt.is_set() and time.time() < deadline:
                if hwnd is None and (run_dir / "hwnd.txt").exists():
                    try:
                        hwnd = int((run_dir / "hwnd.txt").read_text(encoding="utf-8").strip())
                    except ValueError:
                        pass
                if hwnd and (run_dir / "stage.txt").exists():
                    st = (run_dir / "stage.txt").read_text(encoding="utf-8").strip()
                    if st == "done":
                        break
                    if st and st not in seen:
                        time.sleep(0.03)
                        png_path = (run_dir / f"{st}.png") if save_pngs else None
                        sampled = capture_hwnd(user, gdi, hwnd, png_path)
                        if sampled is not None:
                            captures[st] = sampled
                        seen.add(st)
                        (run_dir / f"ack_{st}.txt").write_text("ok", encoding="utf-8")
                time.sleep(0.008)

        thread = threading.Thread(target=watcher, daemon=True)
        thread.start()
        wait_rc = kernel.WaitForSingleObject(proc.process, timeout_ms)
        stop_evt.set()
        thread.join(timeout=3)
        if wait_rc != 0:
            kernel.TerminateJobObject(job, 124)
            raise TimeoutError(f"Compositor harness timed out after {timeout_ms}ms")
    finally:
        if proc.process and not assigned:
            kernel.TerminateProcess(proc.process, 125)
        if assigned:
            kernel.TerminateJobObject(job, 0)
        kernel.CloseHandle(job)
        if proc.thread:
            kernel.CloseHandle(proc.thread)
        if proc.process:
            kernel.CloseHandle(proc.process)
        if desktop:
            user.CloseDesktop(desktop)
        for k, v in env_backup.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    report_path = run_dir / "verify_report.json"
    if not report_path.is_file():
        raise RuntimeError("Compositor harness exited without writing verify_report.json")
    return json.loads(report_path.read_text(encoding="utf-8")), captures


def run_renderer_unit_test(electron: Path, vscode_dir: Path, run_dir: Path, test_rel: str, timeout_ms: int) -> dict:
    kernel, user, _ = init_win32()
    runner = vscode_dir / "test" / "unit" / "electron" / "index.js"
    if not runner.is_file():
        raise FileNotFoundError(f"Missing Electron unit test runner: {runner}")
    xml_out = run_dir / "renderer_unit.xml"
    if xml_out.exists():
        xml_out.unlink()
    log_out = run_dir / "renderer_unit.log"
    env_backup = os.environ.pop("ELECTRON_RUN_AS_NODE", None)
    job = checked(kernel.CreateJobObjectW(None, None))
    desktop = None
    proc = Process()
    assigned = False
    try:
        desktop_name = "MultiplexerRendererTest_" + uuid.uuid4().hex
        desktop = checked(user.CreateDesktopW(desktop_name, None, None, 0, 0x000F01FF, None))
        limits = ExtendedLimits()
        limits.basic.flags = 0x2000
        checked(kernel.SetInformationJobObject(job, 9, c.byref(limits), c.sizeof(limits)))
        startup = Startup(cb=c.sizeof(Startup), flags=1, show=0, desktop=desktop_name)
        argv = [
            str(electron),
            str(runner),
            "--run", test_rel,
            "--reporter", "mocha-junit-reporter",
            "--reporter-options", f"mochaFile={xml_out}",
            "--enable-logging=file",
            f"--log-file={log_out}",
        ]
        cmd = c.create_unicode_buffer(subprocess.list2cmdline(argv))
        checked(kernel.CreateProcessW(str(electron), cmd, None, None, False, 0x08000004, None, str(vscode_dir), c.byref(startup), c.byref(proc)))
        checked(kernel.AssignProcessToJobObject(job, proc.process))
        assigned = True
        kernel.ResumeThread(proc.thread)
        wait_rc = kernel.WaitForSingleObject(proc.process, timeout_ms)
        if wait_rc != 0:
            kernel.TerminateJobObject(job, 124)
            raise TimeoutError(f"Renderer unit test timed out after {timeout_ms}ms")
        exit_code = w.DWORD()
        checked(kernel.GetExitCodeProcess(proc.process, c.byref(exit_code)))
    finally:
        if proc.process and not assigned:
            kernel.TerminateProcess(proc.process, 125)
        if assigned:
            kernel.TerminateJobObject(job, 0)
        kernel.CloseHandle(job)
        if proc.thread:
            kernel.CloseHandle(proc.thread)
        if proc.process:
            kernel.CloseHandle(proc.process)
        if desktop:
            user.CloseDesktop(desktop)
        if env_backup is not None:
            os.environ["ELECTRON_RUN_AS_NODE"] = env_backup

    stats = None
    failures: list[dict[str, str]] = []
    if xml_out.is_file():
        xml_text = xml_out.read_text(encoding="utf-8")
        m_root = re.search(r"<testsuites\b([^>]*)>", xml_text)
        if m_root:
            attrs = dict(re.findall(r'(\w+)="([^"]*)"', m_root.group(1)))
            tests = int(attrs.get("tests", "0"))
            fail_count = int(attrs.get("failures", "0"))
            err_count = int(attrs.get("errors", "0"))
            stats = {"tests": tests, "passes": max(0, tests - fail_count - err_count), "failures": fail_count + err_count}
        for m_fail in re.finditer(r'<testcase\b[^>]*name="([^"]*)"[^>]*>(?:(?!</testcase>).)*?<failure\b[^>]*message="([^"]*)"', xml_text, re.DOTALL):
            failures.append({"name": m_fail.group(1), "message": m_fail.group(2)})
    return {
        "exitCode": exit_code.value,
        "stats": stats,
        "failures": failures,
    }


def validate_captures(captures: dict[str, dict[str, tuple[int, int, int]]]) -> list[str]:
    errors: list[str] = []
    for stage, expected_points in EXPECTED_STAGE_COLORS.items():
        actual = captures.get(stage)
        if not actual:
            errors.append(f"Missing capture for stage '{stage}'")
            continue
        for point, expected_rgb in expected_points.items():
            got = actual.get(point)
            if got != expected_rgb:
                errors.append(f"Stage '{stage}' point '{point}': expected {expected_rgb}, got {got}")
    return errors


def main() -> int:
    if os.name != "nt":
        print("verify_multiplexer_compositor.py requires Windows (Win32 private desktop + PrintWindow).", file=sys.stderr)
        return 2
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--electron", help="Explicit path to Electron executable")
    parser.add_argument("--vscode-dir", default=str(DEFAULT_VSCODE_DIR), help="Path to compiled vscode checkout")
    parser.add_argument("--skip-renderer-tests", action="store_true", help="Skip TileWorkbenchLayout renderer unit tests")
    parser.add_argument("--keep-artifacts", help="Directory to retain screenshots and JSON reports")
    parser.add_argument("--timeout-ms", type=int, default=45000, help="Per-stage timeout in milliseconds")
    args = parser.parse_args()

    electron = resolve_electron(args.electron)
    vscode_dir = Path(args.vscode_dir).resolve(strict=True)
    if args.keep_artifacts:
        run_dir = Path(args.keep_artifacts).resolve()
        run_dir.mkdir(parents=True, exist_ok=True)
        cleanup_dir = False
    else:
        run_dir = Path(tempfile.mkdtemp(prefix="vscodium-multiplexer-verify-"))
        cleanup_dir = True

    try:
        report, captures = run_compositor_suite(electron, vscode_dir, run_dir, save_pngs=bool(args.keep_artifacts), timeout_ms=args.timeout_ms)
        pixel_errors = validate_captures(captures)
        renderer_result = None
        if not args.skip_renderer_tests:
            renderer_test_rel = "vs/workbench/electron-browser/multiplexer/test/tileWorkbenchLayout.test.js"
            if not (vscode_dir / "out" / renderer_test_rel).is_file():
                raise FileNotFoundError(f"Compiled renderer test missing: {vscode_dir / 'out' / renderer_test_rel} (run gulp compile-client)")
            renderer_result = run_renderer_unit_test(electron, vscode_dir, run_dir, renderer_test_rel, args.timeout_ms)

        stages_passed = sum(
            1
            for stage, expected_points in EXPECTED_STAGE_COLORS.items()
            if captures.get(stage)
            and all(captures[stage].get(pt) == rgb for pt, rgb in expected_points.items())
        )
        summary = {
            "electron": str(electron),
            "unit": report.get("unit"),
            "compositor": report.get("compositor"),
            "compositorStagesVerified": stages_passed,
            "pixelErrors": pixel_errors,
            "rendererUnit": renderer_result,
            "error": report.get("error"),
        }
        print(json.dumps(summary, indent=2))

        ok = (
            not report.get("error")
            and (report.get("unit") or {}).get("failures") == 0
            and not pixel_errors
            and (
                renderer_result is None
                or (
                    renderer_result["exitCode"] in (0, 255)
                    and (renderer_result.get("stats") or {}).get("failures") == 0
                    and (renderer_result.get("stats") or {}).get("passes", 0) >= 2
                )
            )
        )
        return 0 if ok else 1
    finally:
        if cleanup_dir:
            shutil.rmtree(run_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
