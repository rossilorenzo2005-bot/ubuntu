#!/usr/bin/env bash
set -e

echo "==> Configurazione ambiente esame ROS2 Jazzy (Ubuntu 24.04)..."

sudo apt-get update -qq
sudo apt-get install -y -qq python3 python3-yaml tree > /dev/null

# Crea /opt/ros/jazzy/setup.bash reale
sudo mkdir -p /opt/ros/jazzy
sudo tee /opt/ros/jazzy/setup.bash > /dev/null << 'EOF'
export ROS_DISTRO="jazzy"
export ROS_VERSION="2"
export ROS_SOURCED="1"
export AMENT_PREFIX_PATH="/opt/ros/jazzy:${AMENT_PREFIX_PATH}"
EOF

# Installa i comandi simulati ros2, colcon, reset-esame
sudo cp .devcontainer/mock_ros2.py /usr/local/bin/ros2
sudo cp .devcontainer/mock_colcon.py /usr/local/bin/colcon
sudo chmod +x /usr/local/bin/ros2 /usr/local/bin/colcon

sudo tee /usr/local/bin/reset-esame > /dev/null << 'EOF'
#!/usr/bin/env bash
rm -f /tmp/ros2_sim_state.json
echo "Stato simulazione azzerato."
echo "Per eliminare un workspace creato, usa: rm -rf ~/<nome_ws>"
EOF
sudo chmod +x /usr/local/bin/reset-esame

# Copia i template sia da template_corso/ sia dalla root (main) in ~/template_corso
mkdir -p "$HOME/template_corso"
if [ -d "template_corso" ]; then
  cp -r template_corso/* "$HOME/template_corso/" 2>/dev/null || true
fi
for item in *; do
  case "$item" in
    README.md|template_corso|.devcontainer|.git) continue ;;
    *) cp -r "$item" "$HOME/template_corso/" 2>/dev/null || true ;;
  esac
done

# Messaggio di benvenuto nel terminale
if ! grep -q "ESAME ROS2 JAZZY" "$HOME/.bashrc"; then
cat >> "$HOME/.bashrc" << 'EOF'

# === ESAME ROS2 JAZZY ===
echo -e "\033[1;33m============================================================\033[0m"
echo -e "\033[1;32m  Ambiente Esame Robotica Biomedica - Ubuntu 24.04 / ROS2   \033[0m"
echo -e "\033[1;33m============================================================\033[0m"
echo "  Regola d'oro: in ogni nuovo terminale esegui prima:"
echo "    source /opt/ros/jazzy/setup.bash"
echo "    source ~/<nome_ws>/install/setup.bash"
echo "  I template del corso sono in: ~/template_corso"
echo ""
EOF
fi

echo "==> Ambiente pronto! Apri un nuovo terminale e inizia dalla Fase 1."
