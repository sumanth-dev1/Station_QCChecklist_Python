import os
import subprocess
import sys
from flask import Blueprint, jsonify

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

update_version_bp = Blueprint('update_version', __name__)


def _run_git(args, repo, env, timeout=15):
    """Run git silently without popping up a console window under pythonw.exe."""
    kwargs = {
        "cwd": repo,
        "stdin": subprocess.DEVNULL,
        "capture_output": True,
        "text": True,
        "env": env,
        "timeout": timeout,
    }
    if sys.platform == "win32":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = subprocess.SW_HIDE
        kwargs["startupinfo"] = startupinfo
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(["git", *args], **kwargs)


@update_version_bp.route('/update_version', methods=['GET', 'POST'])
def update_version():
    env = os.environ.copy()
    env['GIT_TERMINAL_PROMPT'] = '0'
    env['GCM_INTERACTIVE'] = 'never'
    env['GIT_ASKPASS'] = ''

    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    if not os.path.exists(os.path.join(repo, '.git')):
        return jsonify({"status": "uptodate", "message": "Running in production without local git repo."})

    try:
        # Ensure safe directory once without duplicating global config entries
        norm_repo = repo.replace('\\', '/')
        safe_proc = _run_git(["config", "--global", "--get-all", "safe.directory"], repo, env, timeout=5)
        existing_safe = {line.strip() for line in (safe_proc.stdout or "").splitlines() if line.strip()}
        if norm_repo not in existing_safe:
            _run_git(["config", "--global", "--add", "safe.directory", norm_repo], repo, env, timeout=5)

        branch_proc = _run_git(["rev-parse", "--abbrev-ref", "HEAD"], repo, env, timeout=5)
        current_branch = (branch_proc.stdout or "").strip() or 'develop'

        fetch_proc = _run_git(["fetch", "origin", current_branch], repo, env, timeout=15)
        if fetch_proc.returncode != 0:
            output_lines = ((fetch_proc.stdout or "") + (fetch_proc.stderr or "")).splitlines()
            return jsonify({
                "status": "error",
                "step": "fetch",
                "output": output_lines
            })

        local_proc = _run_git(["rev-parse", "HEAD"], repo, env, timeout=5)
        remote_proc = _run_git(["rev-parse", f"origin/{current_branch}"], repo, env, timeout=5)

        local = (local_proc.stdout or "").strip()
        remote = (remote_proc.stdout or "").strip()

        if not local or not remote or local == remote:
            return jsonify({"status": "uptodate"})

        # Never overwrite uncommitted local edits automatically
        status_proc = _run_git(["status", "--porcelain"], repo, env, timeout=5)
        if (status_proc.stdout or "").strip():
            return jsonify({
                "status": "uptodate",
                "message": "Local modifications present; skipped automatic pull."
            })

        # Automatic backup directory ensure before update
        backup_dir = os.path.join(os.path.dirname(__file__), '..', 'backups')
        os.makedirs(backup_dir, exist_ok=True)

        pull_proc = _run_git(["pull", "--ff-only", "origin", current_branch], repo, env, timeout=20)

        commit_after_proc = _run_git(["rev-parse", "HEAD"], repo, env, timeout=5)
        commit_after = (commit_after_proc.stdout or "").strip()

        if pull_proc.returncode == 0:
            if local != commit_after:
                return jsonify({"status": "updated"})
            else:
                return jsonify({"status": "uptodate"})
        else:
            output_lines = ((pull_proc.stdout or "") + (pull_proc.stderr or "")).splitlines()
            return jsonify({
                "status": "error",
                "step": "pull",
                "output": output_lines
            })
    except subprocess.TimeoutExpired:
        return jsonify({"status": "uptodate", "message": "Update check timed out."})
    except Exception as e:
        return jsonify({"status": "uptodate", "message": str(e)})
