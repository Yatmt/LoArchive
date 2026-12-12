; Tauri v2 NSIS 安装与卸载钩子：在覆盖安装或卸载前强制结束后端进程树，
; 避免 PyInstaller 单文件子进程占用 loarchive-backend.exe 导致写入/删除失败。

!macro NSIS_HOOK_PREINSTALL
  nsExec::ExecToStack 'taskkill /F /T /IM loarchive-backend.exe'
  Pop $0
  Pop $1
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  nsExec::ExecToStack 'taskkill /F /T /IM loarchive-backend.exe'
  Pop $0
  Pop $1
!macroend
