#!/usr/bin/env python3
import os
import sys
import re
import json
import time
import glob

GREEN = "\033[1;32m"
YELLOW = "\033[1;33m"
RED = "\033[1;31m"
CYAN = "\033[1;36m"
BOLD = "\033[1m"
RESET = "\033[0m"

STATE_FILE = "/tmp/ros2_sim_state.json"

def load_state():
    if os.path.isfile(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {"gazebo_running": False, "move_group_running": False, "use_sim_time": False}

def save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)

def require_ros_sourced():
    if os.environ.get("ROS_SOURCED") != "1":
        print(f"{RED}bash: ros2: command not found{RESET}")
        print(f"{YELLOW}[Regola d'oro] Hai dimenticato di eseguire: source /opt/ros/jazzy/setup.bash{RESET}")
        sys.exit(127)

def require_ws_sourced():
    if os.environ.get("WORKSPACE_SOURCED") != "1" or not os.environ.get("ROS_WORKSPACE"):
        print(f"{RED}[ERROR] Package non trovato nel workspace!{RESET}")
        print(f"{YELLOW}[Regola d'oro] Hai compilato (colcon build) ed eseguito 'source ~/<nome_ws>/install/setup.bash'?{RESET}")
        sys.exit(1)
    return os.environ["ROS_WORKSPACE"]

def get_pkg_path(ws, pkg_name):
    built = os.environ.get("ROS_BUILT_PACKAGES", "").split(":")
    pkg_path = os.path.join(ws, "src", pkg_name)
    if pkg_name not in built or not os.path.isdir(pkg_path):
        print(f"{RED}Package '{pkg_name}' not found.{RESET}")
        print(f"{YELLOW}Suggerimento: esegui 'colcon build' nella radice {ws} e poi 'source install/setup.bash'.{RESET}")
        sys.exit(1)
    return pkg_path

def check_cmake_installed(pkg_path, folder):
    cmake = os.path.join(pkg_path, "CMakeLists.txt")
    if os.path.isfile(cmake):
        txt = open(cmake, encoding="utf-8", errors="ignore").read()
        if "install" not in txt.lower() or folder not in txt:
            print(f"{RED}[ERROR] Cartella '{folder}' non installata in CMakeLists.txt!{RESET}")
            print(f"{YELLOW}Aggiungi install(DIRECTORY urdf meshes launch config worlds DESTINATION share/${{PROJECT_NAME}}) prima di ament_package().{RESET}")
            sys.exit(1)

def cmd_pkg_create(args):
    build_type = "ament_cmake"
    pkg_name = None
    i = 0
    while i < len(args):
        if args[i] == "--build-type" and i + 1 < len(args):
            build_type = args[i + 1]
            i += 2
        elif not args[i].startswith("-"):
            pkg_name = args[i]
            i += 1
        else:
            i += 1

    if not pkg_name:
        print(f"{RED}Uso: ros2 pkg create --build-type <ament_cmake|ament_python> <nome_pkg>{RESET}")
        sys.exit(1)

    target = os.path.join(os.getcwd(), pkg_name)
    if os.path.exists(target):
        print(f"{RED}[ERROR] La cartella '{pkg_name}' esiste gia!{RESET}")
        sys.exit(1)

    os.makedirs(target)
    if build_type == "ament_cmake":
        os.makedirs(os.path.join(target, "include", pkg_name), exist_ok=True)
        os.makedirs(os.path.join(target, "src"), exist_ok=True)
        with open(os.path.join(target, "CMakeLists.txt"), "w") as f:
            f.write(f"""cmake_minimum_required(VERSION 3.8)
project({pkg_name})

find_package(ament_cmake REQUIRED)

ament_package()
""")
        with open(os.path.join(target, "package.xml"), "w") as f:
            f.write(f"""<?xml version="1.0"?>
<package format="3">
  <name>{pkg_name}</name>
  <version>0.0.0</version>
  <description>Robot package {pkg_name}</description>
  <maintainer email="student@esame.it">student</maintainer>
  <license>MIT</license>
  <buildtool_depend>ament_cmake</buildtool_depend>
  <export><build_type>ament_cmake</build_type></export>
</package>
""")
        print(f"{GREEN}going to create a new package: {pkg_name} (ament_cmake){RESET}")
    elif build_type == "ament_python":
        os.makedirs(os.path.join(target, pkg_name), exist_ok=True)
        os.makedirs(os.path.join(target, "resource"), exist_ok=True)
        open(os.path.join(target, pkg_name, "__init__.py"), "w").close()
        open(os.path.join(target, "resource", pkg_name), "w").close()
        with open(os.path.join(target, "package.xml"), "w") as f:
            f.write(f"""<?xml version="1.0"?>
<package format="3">
  <name>{pkg_name}</name>
  <version>0.0.0</version>
  <description>Python package {pkg_name}</description>
  <maintainer email="student@esame.it">student</maintainer>
  <license>MIT</license>
  <export><build_type>ament_python</build_type></export>
</package>
""")
        with open(os.path.join(target, "setup.py"), "w") as f:
            f.write(f"""from setuptools import find_packages, setup

package_name = '{pkg_name}'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='student',
    maintainer_email='student@esame.it',
    description='Python node package',
    license='MIT',
    entry_points={{
        'console_scripts': [
        ],
    }},
)
""")
        print(f"{GREEN}going to create a new package: {pkg_name} (ament_python){RESET}")
    else:
        print(f"{RED}Build type non supportato: {build_type}{RESET}")
        sys.exit(1)

def validate_urdf(pkg_path, pkg_name, urdf_name, require_inertial=False):
    urdf_path = os.path.join(pkg_path, "urdf", urdf_name)
    if not os.path.isfile(urdf_path):
        print(f"{RED}[ERROR] File URDF non trovato: {urdf_path}{RESET}")
        sys.exit(1)
    txt = open(urdf_path, encoding="utf-8", errors="ignore").read()
    errors = []
    if 'name="world"' not in txt and "name='world'" not in txt:
        errors.append('Manca <link name="world"/> nell URDF.')
    if "worldtobase" not in txt and 'type="fixed"' not in txt:
        errors.append('Manca il giunto fisso worldtobase (type="fixed").')
    if "rbtxxxpkg" in txt:
        errors.append(f"Trovato ancora 'rbtxxxpkg' nell'URDF! Sostituiscilo con '{pkg_name}'.")
    if require_inertial and "<inertial>" not in txt:
        errors.append("Manca il blocco <inertial> nei link: in Gazebo il robot non apparirebbe!")
    if errors:
        for e in errors:
            print(f"{RED}[URDF ERROR] {e}{RESET}")
        sys.exit(1)

def cmd_moveit_setup_assistant():
    ws = require_ws_sourced()
    print(f"{CYAN}[INFO] Avvio MoveIt Setup Assistant (Simulazione 8 Menu)...{RESET}")
    for var, val in [("LC_NUMERIC", "en_US.UTF-8"), ("QT_QPA_PLATFORM", "xcb"), ("LIBGL_ALWAYS_SOFTWARE", "1")]:
        if os.environ.get(var) != val:
            print(f"{YELLOW}[WARNING] Consigliato prima dell'avvio: export {var}={val}{RESET}")
    try:
        urdf_rel = input("1. [Start Screen] Percorso URDF (es. src/miopkg/urdf/miorobot.urdf): ").strip()
        urdf_abs = os.path.join(ws, urdf_rel) if not os.path.isabs(urdf_rel) else urdf_rel
        if not os.path.isfile(urdf_abs):
            print(f"{RED}[ERROR] File URDF non trovato: {urdf_abs}{RESET}")
            sys.exit(1)
        urdf_txt = open(urdf_abs, encoding="utf-8", errors="ignore").read()
        robot_name = os.path.splitext(os.path.basename(urdf_abs))[0]
        joints = re.findall(r'<joint\s+name="([^"]+)"\s+type="(?:revolute|prismatic)"', urdf_txt) or ["j1", "j2", "j3"]
        print(f"{GREEN}   -> Caricato {robot_name}.urdf (giunti: {', '.join(joints)}){RESET}")

        input("2. [Self-Collisions] Premi INVIO per Generate Collision Matrix (10000, 95%)... ")
        grp = input("3. [Planning Groups] Group Name [arm]: ").strip() or "arm"
        base_link = input("   Base Link [world]: ").strip() or "world"
        tip_link = input("   Tip Link [link_tcp]: ").strip() or "link_tcp"
        pose = input("4. [Robot Poses] Pose Name [home]: ").strip() or "home"
        input("5. [ROS 2 Controllers] Premi INVIO per Auto Add JointTrajectoryController... ")
        input("6. [MoveIt Controllers] Premi INVIO per Auto Add FollowJoints Trajectory Controllers... ")
        author = input("7. [Author Information] Nome [studente]: ").strip() or "studente"
        email = input("   Email [studente@esame.it]: ").strip() or "studente@esame.it"
        default_mit = os.path.basename(os.path.dirname(os.path.dirname(urdf_abs))) + "_mit"
        mit_pkg = input(f"8. [Configuration Files] Cartella in src/ [{default_mit}]: ").strip() or default_mit

        mit_dir = os.path.join(ws, "src", mit_pkg)
        cfg_dir = os.path.join(mit_dir, "config")
        lch_dir = os.path.join(mit_dir, "launch")
        os.makedirs(cfg_dir, exist_ok=True)
        os.makedirs(lch_dir, exist_ok=True)

        jl_lines = ["joint_limits:"]
        for j in joints:
            jl_lines += [f"  {j}:", "    has_velocity_limits: true", "    max_velocity: 0.5", "    has_acceleration_limits: false", "    max_acceleration: 0"]
        open(os.path.join(cfg_dir, "joint_limits.yaml"), "w").write("\n".join(jl_lines) + "\n")

        mc_lines = [
            "moveit_controller_manager: moveit_simple_controller_manager/MoveItSimpleControllerManager",
            "moveit_simple_controller_manager:",
            "  controller_names:", "    - arm_controller",
            "  arm_controller:", "    type: FollowJointTrajectory", "    joints:"
        ] + [f"      - {j}" for j in joints]
        open(os.path.join(cfg_dir, "moveit_controllers.yaml"), "w").write("\n".join(mc_lines) + "\n")

        joint_tags = "\n".join([f'        <joint name="{j}" value="0"/>' for j in joints])
        srdf_txt = f'''<?xml version="1.0" encoding="UTF-8"?>
<robot name="{robot_name}">
    <group name="{grp}">
        <chain base_link="{base_link}" tip_link="{tip_link}"/>
    </group>
    <group_state name="{pose}" group="{grp}">
{joint_tags}
    </group_state>
</robot>
'''
        open(os.path.join(cfg_dir, f"{robot_name}.srdf"), "w").write(srdf_txt)
        open(os.path.join(lch_dir, "move_group.launch.py"), "w").write("# Generated by MoveIt\n")
        open(os.path.join(lch_dir, "moveit_rviz.launch.py"), "w").write("# Generated by MoveIt\n")
        open(os.path.join(mit_dir, "CMakeLists.txt"), "w").write(f"cmake_minimum_required(VERSION 3.8)\nproject({mit_pkg})\nfind_package(ament_cmake REQUIRED)\ninstall(DIRECTORY config launch DESTINATION share/${{PROJECT_NAME}})\nament_package()\n")
        open(os.path.join(mit_dir, "package.xml"), "w").write(f'<package format="3"><name>{mit_pkg}</name><version>0.3.0</version><description>MoveIt</description><maintainer email="{email}">{author}</maintainer><license>BSD</license><buildtool_depend>ament_cmake</buildtool_depend></package>\n')
        print(f"\n{GREEN}Package generato in src/{mit_pkg}! Ora fai le 3 modifiche in src/{mit_pkg}/config/.{RESET}")
    except KeyboardInterrupt:
        print("\nSetup Assistant chiuso.")

def cmd_launch(args):
    if len(args) < 2:
        print(f"{RED}Uso: ros2 launch <package> <launch_file> [arg:=val]{RESET}")
        sys.exit(1)

    pkg_name, launch_file = args[0], args[1]
    extra_args = args[2:]

    if pkg_name == "moveit_setup_assistant" and launch_file == "setup_assistant.launch.py":
        cmd_moveit_setup_assistant()
        return

    ws = require_ws_sourced()
    pkg_path = get_pkg_path(ws, pkg_name)
    check_cmake_installed(pkg_path, "launch")

    lch_path = os.path.join(pkg_path, "launch", launch_file)
    if not os.path.isfile(lch_path):
        print(f"{RED}[ERROR] Launch file '{launch_file}' non trovato in {pkg_path}/launch/{RESET}")
        sys.exit(1)

    lch_txt = open(lch_path, encoding="utf-8", errors="ignore").read()

    if launch_file == "rviz.launch.py":
        errors = []
        if "rbtxxxpkg" in lch_txt:
            errors.append(f"Trovato 'rbtxxxpkg' in rviz.launch.py! Sostituiscilo con '{pkg_name}'.")
        if "rbtxxx.urdf" in lch_txt:
            errors.append("Trovato 'rbtxxx.urdf' in rviz.launch.py!")
        if re.search(r"['\"]rviz['\"]\s*,\s*LaunchConfiguration", lch_txt):
            errors.append("Percorso RViz errato (riga 49): usa 'config' invece di 'rviz'!")
        if errors:
            for e in errors: print(f"{RED}[LAUNCH ERROR] {e}{RESET}")
            sys.exit(1)
        m = re.search(r"default_value\s*=\s*['\"]([^'\"]+\.urdf)['\"]", lch_txt)
        validate_urdf(pkg_path, pkg_name, m.group(1) if m else "robot.urdf", require_inertial=False)
        print(f"{GREEN}[INFO] RViz2 avviato correttamente! Digita 'save' + INVIO per salvare config/config.rviz (Ctrl+C per uscire).{RESET}")
        try:
            while True:
                if input("rviz2> ").strip().lower() == "save":
                    os.makedirs(os.path.join(pkg_path, "config"), exist_ok=True)
                    cfg = os.path.join(pkg_path, "config", "config.rviz")
                    open(cfg, "w").write("# Saved RViz2 config\n")
                    print(f"{GREEN}[INFO] Salvato: {cfg}{RESET}")
        except KeyboardInterrupt:
            print("\n[INFO] RViz2 terminato.")

    elif launch_file == "rviz_gaz.launch.py":
        errors = []
        if "rbtxxxpkg" in lch_txt: errors.append("Trovato 'rbtxxxpkg' in rviz_gaz.launch.py!")
        if "worldxxx.sdf" in lch_txt: errors.append("Trovato 'worldxxx.sdf' in rviz_gaz.launch.py!")
        if "rbtxxx.urdf" in lch_txt: errors.append("Trovato 'rbtxxx.urdf' in rviz_gaz.launch.py!")
        if errors:
            for e in errors: print(f"{RED}[LAUNCH ERROR] {e}{RESET}")
            sys.exit(1)
        m = re.search(r"['\"]([^'\"]+\.urdf)['\"]", lch_txt)
        validate_urdf(pkg_path, pkg_name, m.group(1) if m else "robot.urdf", require_inertial=True)
        print(f"{GREEN}[INFO] Gazebo Sim + RViz2 avviati. Robot spawnato correttamente! (Ctrl+C per uscire){RESET}")
        try:
            while True: time.sleep(1)
        except KeyboardInterrupt:
            print("\n[INFO] Gazebo chiuso.")

    elif launch_file == "rviz_gaz_control.launch.py":
        errors = []
        if "rbtxxxpkg" in lch_txt: errors.append("Trovato 'rbtxxxpkg' in rviz_gaz_control.launch.py!")
        if "worldexexxx.sdf" in lch_txt: errors.append("Trovato 'worldexexxx.sdf' in rviz_gaz_control.launch.py!")
        if "rbtxxx.urdf" in lch_txt: errors.append("Trovato 'rbtxxx.urdf' in rviz_gaz_control.launch.py!")
        for line in lch_txt.splitlines():
            s = line.strip()
            if "joint_state_publisher_gui_node" in s and "add_action" in s and not s.startswith("#"):
                errors.append("ERRORE CRITICO (riga 168): joint_state_publisher_gui_node NON e commentato con '#'!")
        gaz_files = glob.glob(os.path.join(pkg_path, "urdf", "*.gazebo"))
        if not gaz_files:
            errors.append("File urdf/<nome_robot>.gazebo non trovato!")
        else:
            gtxt = open(gaz_files[0], encoding="utf-8", errors="ignore").read()
            if "rbtxxxpkg" in gtxt: errors.append(f"Trovato 'rbtxxxpkg' in {os.path.basename(gaz_files[0])}!")
            if "<ros2_control" not in gtxt: errors.append("Manca <ros2_control> nel file .gazebo!")
        if not os.path.isfile(os.path.join(pkg_path, "config", "controller_position.yaml")):
            errors.append("Manca config/controller_position.yaml!")
        if errors:
            for e in errors: print(f"{RED}[CONTROL ERROR] {e}{RESET}")
            sys.exit(1)

        st = load_state()
        st["gazebo_running"] = True
        save_state(st)
        print(f"{GREEN}[INFO] Configured and activated joint_state_broadcaster{RESET}")
        print(f"{GREEN}[INFO] Configured and activated arm_controller{RESET}")
        print("Simulazione attiva. Apri Terminale 2 per RQT / MoveIt / Python (Ctrl+C per uscire).")
        try:
            while True: time.sleep(1)
        except KeyboardInterrupt:
            st = load_state(); st["gazebo_running"] = False; save_state(st)
            print("\n[INFO] Simulazione terminata.")

    elif launch_file == "move_group.launch.py":
        cfg_dir = os.path.join(pkg_path, "config")
        errors = []
        jl = os.path.join(cfg_dir, "joint_limits.yaml")
        if os.path.isfile(jl):
            jtxt = open(jl, encoding="utf-8", errors="ignore").read()
            if "has_acceleration_limits: false" in jtxt or re.search(r"max_acceleration:\s*0(\.0+)?\s*$", jtxt, re.M):
                errors.append("joint_limits.yaml: imposta has_acceleration_limits: true e max_acceleration > 0!")
        else:
            errors.append("Manca config/joint_limits.yaml!")
        mc = os.path.join(cfg_dir, "moveit_controllers.yaml")
        if os.path.isfile(mc):
            mtxt = open(mc, encoding="utf-8", errors="ignore").read()
            if "action_ns: follow_joint_trajectory" not in mtxt or "default: true" not in mtxt:
                errors.append("moveit_controllers.yaml: aggiungi 'action_ns: follow_joint_trajectory' e 'default: true'!")
        else:
            errors.append("Manca config/moveit_controllers.yaml!")
        srdfs = glob.glob(os.path.join(cfg_dir, "*.srdf"))
        if srdfs:
            stxt = open(srdfs[0], encoding="utf-8", errors="ignore").read()
            if 'name="conf01"' not in stxt or 'name="conf02"' not in stxt:
                errors.append("File .srdf: mancano le pose 'conf01' e 'conf02'!")
        else:
            errors.append("File .srdf non trovato in config/!")
        if errors:
            for e in errors: print(f"{RED}[MOVEIT ERROR] {e}{RESET}")
            sys.exit(1)

        st = load_state(); st["move_group_running"] = True; save_state(st)
        print(f"{GREEN}[INFO] [move_group]: You can start planning now! (Ctrl+C per uscire){RESET}")
        try:
            while True: time.sleep(1)
        except KeyboardInterrupt:
            st = load_state(); st["move_group_running"] = False; save_state(st)
            print("\n[INFO] move_group terminato.")

    elif launch_file == "moveit_rviz.launch.py":
        print(f"{GREEN}[INFO] MoveIt RViz2 pronto. Digita home, conf01 o conf02 per Plan & Execute (Ctrl+C per uscire):{RESET}")
        try:
            while True:
                pose = input("MoveIt GoalState> ").strip()
                if pose in ("home", "conf01", "conf02"):
                    if not load_state().get("use_sim_time"):
                        print(f"{YELLOW}[WARN] Planning OK, ma Gazebo non si muove! Esegui in Terminale 4: ros2 param set /move_group use_sim_time true{RESET}")
                    else:
                        print(f"{GREEN}[INFO] Plan & Execute verso '{pose}' completato su Gazebo!{RESET}")
        except KeyboardInterrupt:
            print("\n[INFO] MoveIt RViz2 chiuso.")
    else:
        print(f"{GREEN}[INFO] Avvio {pkg_name}/{launch_file} completato.{RESET}")

def cmd_run(args):
    if len(args) < 2:
        print(f"{RED}Uso: ros2 run <package> <executable>{RESET}")
        sys.exit(1)
    pkg, exe = args[0], args[1]

    if pkg == "rqt_joint_trajectory_controller":
        if not load_state().get("gazebo_running"):
            print(f"{YELLOW}[WARN] Avvia prima rviz_gaz_control.launch.py nel Terminale 1!{RESET}")
        else:
            print(f"{GREEN}[INFO] RQT connesso a /controller_manager -> arm_controller (ON). (Ctrl+C per uscire){RESET}")
            try:
                while True: time.sleep(1)
            except KeyboardInterrupt:
                print("\n[INFO] RQT chiuso.")
        return

    if pkg == "tf2_ros" and exe == "tf2_echo":
        print("At time 12.450\n- Translation: [0.245, 0.000, 0.512]\n- Rotation: [0.000, 0.000, 0.000, 1.000]")
        return

    ws = require_ws_sourced()
    pkg_path = get_pkg_path(ws, pkg)
    setup_py = os.path.join(pkg_path, "setup.py")
    if not os.path.isfile(setup_py) or exe not in open(setup_py, encoding="utf-8", errors="ignore").read():
        print(f"{RED}[ERROR] Registra '{exe} = {pkg}.{exe}:main' in console_scripts dentro setup.py!{RESET}")
        sys.exit(1)
    py_file = os.path.join(pkg_path, pkg, f"{exe}.py")
    if not os.path.isfile(py_file):
        print(f"{RED}[ERROR] File {py_file} non trovato!{RESET}")
        sys.exit(1)
    ptxt = open(py_file, encoding="utf-8", errors="ignore").read()
    m_n = re.search(r"joint_names\s*=\s*\[([^\]]+)\]", ptxt)
    m_p = re.search(r"point\.positions\s*=\s*\[([^\]]+)\]", ptxt)
    m_v = re.search(r"point\.velocities\s*=\s*\[([^\]]+)\]", ptxt)
    if m_n and m_p and m_v:
        l1 = len([x for x in m_n.group(1).split(",") if x.strip()])
        l2 = len([x for x in m_p.group(1).split(",") if x.strip()])
        l3 = len([x for x in m_v.group(1).split(",") if x.strip()])
        if not (l1 == l2 == l3):
            print(f"{RED}[ERROR] Lunghezze diverse: joint_names({l1}), positions({l2}), velocities({l3})!{RESET}")
            sys.exit(1)
    print(f"{GREEN}[INFO] [{exe}]: Publishing joint angles.{RESET}")

def cmd_param(args):
    if len(args) >= 4 and args[0] == "set" and args[1] == "/move_group" and args[2] == "use_sim_time" and args[3].lower() == "true":
        st = load_state(); st["use_sim_time"] = True; save_state(st)
        print(f"{GREEN}Set parameter successful{RESET}")
    else:
        print(f"{YELLOW}Uso: ros2 param set /move_group use_sim_time true{RESET}")

def main():
    require_ros_sourced()
    args = sys.argv[1:]
    if not args:
        print("usage: ros2 {pkg,launch,run,param} ...")
        sys.exit(0)
    if args[0] == "pkg" and len(args) > 1 and args[1] == "create":
        cmd_pkg_create(args[2:])
    elif args[0] == "launch":
        cmd_launch(args[1:])
    elif args[0] == "run":
        cmd_run(args[1:])
    elif args[0] == "param":
        cmd_param(args[1:])
    else:
        print(f"{YELLOW}Comando 'ros2 {args[0]}' non necessario per l'esame.{RESET}")

if __name__ == "__main__":
    main()
