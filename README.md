# Ambiente Simulato Esame Robotica Biomedica (ROS2 Jazzy / GitHub Codespaces)

Questo repository crea un vero container **Ubuntu 24.04** con **VS Code** e **Terminale Bash reale** su GitHub Codespaces, utilizzabile anche da **iPad** (via Safari/Chrome).

## Come iniziare
1. Clicca su **Code → Codespaces → Create codespace on main**.
2. I file template del corso si trovano in `~/template_corso` (puoi sostituirli con i file reali del tuo corso caricandoli nella cartella `template_corso/`).
3. Apri il terminale in VS Code e segui la **Guida Operativa** dalla Fase 1 alla Fase 6.

## Regola d'oro (verificata dal simulatore!)
In ogni nuovo terminale esegui sempre prima:
```bash
source /opt/ros/jazzy/setup.bash
source ~/<nome_ws>/install/setup.bash
```

## Comandi extra utili
- `reset-esame`: azzera lo stato della simulazione (Gazebo/MoveIt).
