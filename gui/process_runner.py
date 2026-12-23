"""
process_runner.py — รัน bash script เดิมผ่าน subprocess.Popen() แบบ background

กติกาบังคับ (ตาม Security Requirements ของโปรเจกต์):
  - ใช้ Argument List เสมอ (ไม่ประกอบเป็น string, ไม่ใช้ shell=True)
  - ใช้ absolute path ของตัว script
  - กำหนด cwd เป็น Project Directory เสมอ
  - stdout/stderr ถูกอ่านแบบ real-time ผ่าน thread + queue.Queue
  - รองรับ stop/terminate โดยไม่ทำให้ GUI ค้าง
  - คืนค่า exit code จริงให้ผู้เรียกไปตัดสินใจเอง (ไม่เดาเอง)
"""
from __future__ import annotations

import os
import queue
import subprocess
import threading
from dataclasses import dataclass, field
from typing import Callable, List, Optional


@dataclass
class ProcessEvent:
    kind: str                      # "line" | "done" | "error"
    stream: str = ""               # "stdout" | "stderr" (สำหรับ kind == "line")
    text: str = ""
    exit_code: Optional[int] = None
    error: str = ""


class ProcessRunner:
    """
    รัน command หนึ่งตัว (argv list) เป็น background thread
    อ่านผลผ่าน .events (queue.Queue) ด้วย GUI mainloop (root.after polling)
    """

    def __init__(self) -> None:
        self._proc: Optional[subprocess.Popen] = None
        self._thread: Optional[threading.Thread] = None
        self.events: "queue.Queue[ProcessEvent]" = queue.Queue()
        self._stop_requested = threading.Event()
        self._lock = threading.Lock()

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def start(self, argv: List[str], cwd: str, env: Optional[dict] = None) -> None:
        """เริ่มรัน command ใหม่ (ต้องไม่มี process เดิมค้างอยู่)"""
        if self.is_running:
            raise RuntimeError("มี process กำลังรันอยู่แล้ว กรุณา Stop ก่อน")
        if not argv or not os.path.isabs(argv[0]):
            raise ValueError("ต้องเรียกด้วย absolute path ของ script เท่านั้น")

        self._stop_requested.clear()
        self._thread = threading.Thread(
            target=self._run, args=(argv, cwd, env), daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        """ขอยกเลิก process ที่กำลังรันอยู่ (terminate -> kill ถ้าจำเป็น)"""
        self._stop_requested.set()
        with self._lock:
            proc = self._proc
        if proc is None or proc.poll() is not None:
            return
        try:
            proc.terminate()
        except OSError:
            pass

    def force_kill(self) -> None:
        with self._lock:
            proc = self._proc
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass

    # ------------------------------------------------------------------
    def _run(self, argv: List[str], cwd: str, env: Optional[dict]) -> None:
        full_env = os.environ.copy()
        if env:
            full_env.update(env)
        try:
            proc = subprocess.Popen(
                argv,
                cwd=cwd,
                env=full_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                universal_newlines=True,
                shell=False,  # ห้าม shell=True เด็ดขาด
            )
        except (OSError, ValueError) as exc:
            self.events.put(ProcessEvent(kind="error", error=str(exc)))
            return

        with self._lock:
            self._proc = proc

        t_out = threading.Thread(target=self._pump, args=(proc.stdout, "stdout"), daemon=True)
        t_err = threading.Thread(target=self._pump, args=(proc.stderr, "stderr"), daemon=True)
        t_out.start()
        t_err.start()

        exit_code = proc.wait()
        t_out.join(timeout=2)
        t_err.join(timeout=2)

        if self._stop_requested.is_set():
            self.events.put(ProcessEvent(kind="line", stream="stderr",
                                          text="[*] Process ถูกยกเลิกโดยผู้ใช้ (Stop)"))

        self.events.put(ProcessEvent(kind="done", exit_code=exit_code))

    def _pump(self, stream, name: str) -> None:
        if stream is None:
            return
        try:
            for line in iter(stream.readline, ""):
                if line == "":
                    break
                self.events.put(ProcessEvent(kind="line", stream=name, text=line.rstrip("\n")))
        except (OSError, ValueError):
            pass
        finally:
            try:
                stream.close()
            except OSError:
                pass


class SequenceRunner:
    """
    รันหลาย stage ตามลำดับ (สำหรับปุ่ม 'Run Full MICROSOC')
    เรียก on_stage_done(stage_name, exit_code) หลังแต่ละ stage จบ
    หยุดลำดับถ้า stop_requested ถูกตั้งระหว่างทาง
    """

    def __init__(self) -> None:
        self.runner = ProcessRunner()
        self._stop_requested = threading.Event()

    def stop(self) -> None:
        self._stop_requested.set()
        self.runner.stop()

    @property
    def is_running(self) -> bool:
        return self.runner.is_running
