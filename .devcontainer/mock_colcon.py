#!/usr/bin/env python3
import os
import sys
import time

GREEN = "\033[1;32m"
YELLOW = "\033[1;33m"
RED = "\033[1;31m"
CYAN = "\033[1;36m"
RESET = "\033[0m"

def main():
    args = sys.argv[1:]
    if not args or args[0] != "build":
        print(f"{RED}Uso supportato: colcon build [--packages-select <pkg>]{RESET}")
        sys.exit(1)

    cwd = os.getcwd()
    src_dir = os.path.join(cwd, "src")
    if not os.path.isdir(src_dir):
        print(f"{RED}[ERROR] Cartella 'src/' non trovata in {cwd}.{RESET}")
        print("Ricorda: esegui sempre 'colcon build' dalla radice del workspace (~/<nome_ws>).")
        sys.exit(1)

    selected = None
    if "--packages-select" in args:
        idx = args.index("--packages-select")
        if idx + 1 < len(args):
            selected = args[idx + 1]
        else:
            print(f"{RED}[ERROR] Specifica il nome del package dopo --packages-select{RESET}")
            sys.exit(1)

    pkgs = []
    for entry in sorted(os.listdir(src_dir)):
        p_path = os.path.join(src_dir, entry)
        if os.path.isdir(p_path) and os.path.isfile(os.path.join(p_path, "package.xml")):
            if selected is None or entry == selected:
                pkgs.append((entry, p_path))

    if not pkgs:
        if selected:
            print(f"{RED}[ERROR] Package '{selected}' non trovato in src/{RESET}")
            sys.exit(1)
        print("Summary: 0 packages finished [0.10s]")
        _write_install(cwd, [])
        sys.exit(0)

    os.makedirs(os.path.join(cwd, "build"), exist_ok=True)
    os.makedirs(os.path.join(cwd, "install"), exist_ok=True)
    os.makedirs(os.path.join(cwd, "log"), exist_ok=True)

    built = []
    t0 = time.time()

    for pkg_name, pkg_path in pkgs:
        print(f"Starting >>> {CYAN}{pkg_name}{RESET}")
        time.sleep(0.25)

        cmake_path = os.path.join(pkg_path, "CMakeLists.txt")
        setup_py = os.path.join(pkg_path, "setup.py")

        if os.path.isfile(cmake_path):
            with open(cmake_path, "r", encoding="utf-8", errors="ignore") as f:
                cmake_txt = f.read()

            expected_dirs = [d for d in ["urdf", "meshes", "launch", "config", "worlds"]
                             if os.path.isdir(os.path.join(pkg_path, d))]
            if expected_dirs and "install" not in cmake_txt.lower():
                print(f"{YELLOW}--- stderr: {pkg_name}")
                print(f"WARNING: Trovate cartelle {expected_dirs} ma manca install(DIRECTORY ...) in CMakeLists.txt!{RESET}")
            elif expected_dirs:
                missing_in_cmake = [d for d in expected_dirs if d not in cmake_txt]
                if missing_in_cmake:
                    print(f"{YELLOW}--- stderr: {pkg_name}")
                    print(f"WARNING: Le cartelle {missing_in_cmake} non sono elencate in install(DIRECTORY ...).{RESET}")

            if "ament_package()" in cmake_txt and "install" in cmake_txt.lower():
                if cmake_txt.lower().find("install") > cmake_txt.find("ament_package()"):
                    print(f"{RED}CMake Error: install(DIRECTORY ...) deve trovarsi PRIMA di ament_package()!{RESET}")
                    sys.exit(1)

        elif os.path.isfile(setup_py):
            with open(setup_py, "r", encoding="utf-8", errors="ignore") as f:
                setup_txt = f.read()
            try:
                compile(setup_txt, setup_py, "exec")
            except SyntaxError as e:
                print(f"{RED}SyntaxError in setup.py riga {e.lineno}: {e.msg}{RESET}")
                sys.exit(1)

        built.append(pkg_name)
        print(f"Finished <<< {GREEN}{pkg_name}{RESET} [0.25s]")

    _write_install(cwd, built, merge_existing=(selected is not None))
    dt = time.time() - t0
    print(f"\nSummary: {len(built)} package(s) finished [{dt:.2f}s]")

def _write_install(cwd, pkgs, merge_existing=False):
    install_dir = os.path.join(cwd, "install")
    os.makedirs(install_dir, exist_ok=True)
    pkg_list_file = os.path.join(install_dir, ".built_packages")

    existing = set()
    if merge_existing and os.path.isfile(pkg_list_file):
        with open(pkg_list_file, "r") as f:
            existing = set(line.strip() for line in f if line.strip())
    all_pkgs = sorted(existing.union(pkgs))

    with open(pkg_list_file, "w") as f:
        for p in all_pkgs:
            f.write(p + "\n")

    with open(os.path.join(install_dir, "setup.bash"), "w") as f:
        f.write(f'export ROS_WORKSPACE="{cwd}"\n')
        f.write('export WORKSPACE_SOURCED="1"\n')
        f.write(f'export ROS_BUILT_PACKAGES="{":".join(all_pkgs)}"\n')

if __name__ == "__main__":
    main()
