import subprocess
import sys


def main():
    commands = [
        [sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'tests', '-v'],
        [sys.executable, '-B', 'incident.py', '--cut', 'all', '--payload-mib', '8'],
    ]
    results = []
    for command in commands:
        completed = subprocess.run(command, check=False)
        results.append(completed.returncode)
    return 0 if all(code == 0 for code in results) else 1


if __name__ == '__main__':
    sys.exit(main())
