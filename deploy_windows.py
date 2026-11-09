#!/usr/bin/env python3
"""
DealHunter Windows Task Scheduler Deployment Script
Creates a scheduled task to run DealHunter continuously on Windows.
"""
import os
import sys
import subprocess
import argparse
from pathlib import Path


def get_python_exe():
    """Get the current Python executable path."""
    return sys.executable


def get_project_path():
    """Get the project root path."""
    return Path(__file__).parent.absolute()


def create_task_scheduler_xml(task_name, python_exe, script_path, working_dir, env_vars=None):
    """Generate XML for Windows Task Scheduler."""
    env_string = ""
    if env_vars:
        env_string = " ".join([f"{k}={v}" for k, v in env_vars.items()])
    
    # Escape paths for XML
    python_exe = python_exe.replace("&", "&").replace("<", "<").replace(">", ">")
    script_path = script_path.replace("&", "&").replace("<", "<").replace(">", ">")
    working_dir = working_dir.replace("&", "&").replace("<", "<").replace(">", ">")
    env_string = env_string.replace("&", "&").replace("<", "<").replace(">", ">")
    
    xml = f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>DealHunter - Automated deal tracking for online stores</Description>
    <Author>DealHunter</Author>
  </RegistrationInfo>
  <Triggers>
    <BootTrigger>
      <Enabled>true</Enabled>
      <Delay>PT30S</Delay>
    </BootTrigger>
    <IdleTrigger>
      <Enabled>true</Enabled>
    </IdleTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings>
      <Duration>PT10M</Duration>
      <WaitTimeout>PT1H</WaitTimeout>
      <StopOnIdleEnd>true</StopOnIdleEnd>
      <RestartOnIdle>true</RestartOnIdle>
    </IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <UseUnifiedSchedulingEngine>true</UseUnifiedSchedulingEngine>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{python_exe}</Command>
      <Arguments>-m dealhunter</Arguments>
      <WorkingDirectory>{working_dir}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>"""
    return xml


def deploy_windows_task(task_name="DealHunter", env_vars=None):
    """Deploy DealHunter as a Windows Task Scheduler task."""
    python_exe = get_python_exe()
    project_path = get_project_path()
    script_path = project_path / "src" / "dealhunter" / "__main__.py"
    
    print(f"Python executable: {python_exe}")
    print(f"Project path: {project_path}")
    print(f"Script path: {script_path}")
    
    # Verify paths exist
    if not Path(python_exe).exists():
        print(f"ERROR: Python executable not found: {python_exe}")
        return False
    
    if not script_path.exists():
        print(f"ERROR: Script not found: {script_path}")
        return False
    
    # Create temporary XML file
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w', suffix='.xml', delete=False, encoding='utf-16') as f:
        xml_content = create_task_scheduler_xml(
            task_name, python_exe, str(script_path), str(project_path), env_vars
        )
        f.write(xml_content)
        xml_file = f.name
    
    try:
        # Delete existing task if it exists
        subprocess.run(
            ['schtasks', '/Delete', '/TN', task_name, '/F'],
            capture_output=True, text=True
        )
        
        # Create new task
        result = subprocess.run(
            ['schtasks', '/Create', '/TN', task_name, '/XML', xml_file],
            capture_output=True, text=True
        )
        
        if result.returncode == 0:
            print(f"SUCCESS: Task '{task_name}' created successfully")
            print("The task will run on system boot and when idle")
            return True
        else:
            print(f"ERROR: Failed to create task: {result.stderr}")
            return False
            
    finally:
        # Clean up temp file
        try:
            os.unlink(xml_file)
        except Exception:
            pass


def remove_windows_task(task_name="DealHunter"):
    """Remove the DealHunter Windows Task Scheduler task."""
    result = subprocess.run(
        ['schtasks', '/Delete', '/TN', task_name, '/F'],
        capture_output=True, text=True
    )
    
    if result.returncode == 0:
        print(f"SUCCESS: Task '{task_name}' removed")
        return True
    else:
        print(f"ERROR: Failed to remove task: {result.stderr}")
        return False


def show_task_status(task_name="DealHunter"):
    """Show the status of the DealHunter task."""
    result = subprocess.run(
        ['schtasks', '/Query', '/TN', task_name, '/V', '/FO', 'LIST'],
        capture_output=True, text=True
    )
    
    if result.returncode == 0:
        print(result.stdout)
    else:
        print(f"Task '{task_name}' not found or error: {result.stderr}")


def main():
    parser = argparse.ArgumentParser(description="DealHunter Windows Task Scheduler Deployment")
    parser.add_argument('action', choices=['install', 'remove', 'status'], help='Action to perform')
    parser.add_argument('--name', default='DealHunter', help='Task name (default: DealHunter)')
    parser.add_argument('--email-user', help='Gmail username for notifications')
    parser.add_argument('--email-pass', help='Gmail app password for notifications')
    parser.add_argument('--email-to', help='Destination email for notifications')
    
    args = parser.parse_args()
    
    env_vars = {}
    if args.email_user:
        env_vars['DEALHUNTER_EMAIL_USER'] = args.email_user
    if args.email_pass:
        env_vars['DEALHUNTER_EMAIL_PASS'] = args.email_pass
    if args.email_to:
        env_vars['DEALHUNTER_EMAIL_TO'] = args.email_to
    
    if args.action == 'install':
        deploy_windows_task(args.name, env_vars)
    elif args.action == 'remove':
        remove_windows_task(args.name)
    elif args.action == 'status':
        show_task_status(args.name)


if __name__ == '__main__':
    main()