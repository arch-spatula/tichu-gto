"""Run one study per Codex session in a dedicated Git worktree."""

from datetime import datetime, timedelta
import fcntl
import os
from pathlib import Path
import re
import subprocess
import sys
import time

PROMPT = """이 저장소의 티츄 연구를 자율 진행한다. program.md의 현재 연구 지침과
docs/research-topics.md, 최근 연구 결과와 git 상태를 읽어라. 이전 실행의 미완료
연구가 있으면 먼저 재개하고, 없으면 program.md의 주제 종료와 보류 규칙을 통과하는
직전 후속 가설 또는 남은 실행 가능한 질문 하나를 고른다. 규칙에 걸린 주제는
보류하고, 보류 주제는 docs/holds 기록의 재개 조건이 충족될 때만 고른다.
실행 가능한 질문이 없으면 program.md의 새 주제 제안 규칙에 따라 주제 하나를
목록에 추가하고 그 주제로 연구한다.
연구 하나만 수행한다. 가설, 새 시드, 표본과 채택 기준을 실행 전 plan.md에 저장한다.
검증 데이터를 재사용하지 말고 중간 결과를 보존한다. 기각도 정상 완료다.
Nix 환경의 python3 -B와 PYTHONPATH=.을 사용한다. 병렬 처리가 불가능하면
단일 프로세스로 평가한다. 관련 실험 테스트와 전체 테스트를 실행해 검증한다.
notes.md에 수치, 판정, 재현 방법을 남기고, 다음 후보 가설이 종료 규칙을 통과하는지
적는다. 주제를 보류하면 docs/holds/<주제 번호>.md를 남긴다. 실험 없이 보류만 하는
것도 정상 완료다. docs/research-topics.md의 상태와 링크를 갱신한다.
연구 관련 파일만 명시적으로 스테이징하고
git diff --cached --check 후 로컬 커밋 하나를 만든다. git 작성자 환경은 제공된다.
브랜치 변경, 푸시, 외부 전송, 서비스 조작, 자동화 파일 변경은 하지 않는다.
다른 실행 가능한 주제가 있으면 개별 주제의 장애를 기록하고 다음 주제를 택한다.
같은 가설을 반복하거나 할당량을 채우려고 가설을 만들지 않는다.
마지막 응답 첫 줄은 아래 중 하나만 쓰고 다음 줄부터 요약과 근거를 적는다.
COMMITTED  연구 하나를 검증하고 커밋함
EXHAUSTED  미완료 연구, 실행 가능한 주제, 규칙을 통과하는 새 주제 제안이 모두 없음
BLOCKED  전체 진행에 사용자 결정이나 환경 복구가 필요함
"""


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def usage_wait(output, now):
    """Seconds to wait when Codex reports a usage limit, otherwise None."""
    if "usage limit" not in output:
        return None
    match = re.search(r"try again at (\d{1,2}):(\d{2})\s*([AP]M)", output)
    if match:
        hour = int(match[1]) % 12 + (12 if match[3] == "PM" else 0)
        reset = now.replace(hour=hour, minute=int(match[2]), second=0, microsecond=0)
        if reset <= now:
            reset += timedelta(days=1)
        return (reset - now).total_seconds() + 60
    match = re.search(r"try again in (\d+) (minute|hour|day)", output)
    if match:
        unit = {"minute": 60, "hour": 3600, "day": 86400}[match[2]]
        return int(match[1]) * unit + 60
    return 3600


def pause(seconds):
    """Wait by wall-clock time, so time spent suspended counts toward the wait."""
    deadline = time.time() + seconds
    while (left := deadline - time.time()) > 0:
        time.sleep(min(left, 60))


def codex(prompt, report):
    """Run one session, echoing its output to the service log."""
    process = subprocess.Popen(
        ["codex", "exec", "--approve-for-me", "--ephemeral", "--color", "never",
         "-o", str(report), "-"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True,
    )
    process.stdin.write(prompt)
    process.stdin.close()
    tail = []
    for line in process.stdout:
        print(line, end="", flush=True)
        tail = (tail + [line])[-50:]
    return process.wait(), "".join(tail)


def run(state):
    instructions = state / "AGENTS.md"
    prompt = (instructions.read_text() + "\n" if instructions.exists() else "") + PROMPT
    while True:
        if git("branch", "--show-current") != "research/loop":
            return "BLOCKED 잘못된 연구 브랜치"
        head = git("rev-parse", "HEAD")
        report = state / "last.txt"
        report.unlink(missing_ok=True)
        print("연구 시작", head, flush=True)
        code, output = codex(prompt, report)
        if code:
            wait = usage_wait(output, datetime.now())
            if wait is None:
                return f"BLOCKED Codex 종료 코드 {code}"
            # Unfinished files stay in place; the next session resumes them.
            print(f"사용량 한도, {wait / 60:.0f}분 후 재개", flush=True)
            pause(wait)
            continue
        message = report.read_text().strip() if report.exists() else ""
        status = message.partition("\n")[0].strip()
        clean = not git("status", "--porcelain")
        if status == "EXHAUSTED" and clean and head == git("rev-parse", "HEAD"):
            return message
        if status == "BLOCKED":
            return message
        if (status != "COMMITTED" or not clean or git("branch", "--show-current") != "research/loop"
                or git("log", "-1", "--format=%P") != head):
            return "BLOCKED 단일 커밋과 깨끗한 작업 트리를 확인할 수 없음"
        files = git("diff", "--name-only", head, "HEAD").splitlines()
        if "docs/research-topics.md" not in files or not any(
                (p.startswith("experiments/") and p.endswith("/notes.md"))
                or (p.startswith("docs/holds/") and p.endswith(".md")) for p in files):
            return "BLOCKED 연구 목록 또는 결과 기록 누락"
        print("연구 완료", git("log", "-1", "--oneline"), flush=True)
        time.sleep(10)


if __name__ == "__main__":
    state = Path.cwd().parent
    stop = state / "stopped"
    with (state / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if stop.exists():
            sys.exit(stop.read_text())
        for field, fmt in (("NAME", "%an"), ("EMAIL", "%ae")):
            value = git("log", "-1", "--format=" + fmt)
            os.environ["GIT_AUTHOR_" + field] = os.environ["GIT_COMMITTER_" + field] = value
        reason = run(state)
        stop.write_text(reason + "\n")
        print(reason, flush=True)
        sys.exit(0 if reason.startswith("EXHAUSTED") else 1)
