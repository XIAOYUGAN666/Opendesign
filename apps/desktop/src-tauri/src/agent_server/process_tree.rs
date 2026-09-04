#[cfg(windows)]
mod platform {
    use std::{
        io,
        mem::{size_of, zeroed},
        os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle, RawHandle},
        ptr::null,
    };

    use windows_sys::Win32::{
        Foundation::HANDLE,
        System::{
            JobObjects::{
                AssignProcessToJobObject, CreateJobObjectW, JobObjectExtendedLimitInformation,
                SetInformationJobObject, JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
                JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
            },
            Threading::{
                OpenProcess, PROCESS_QUERY_LIMITED_INFORMATION, PROCESS_SET_QUOTA,
                PROCESS_TERMINATE,
            },
        },
    };

    pub struct ProcessTreeGuard {
        _job: OwnedHandle,
    }

    impl ProcessTreeGuard {
        pub fn attach(pid: u32) -> io::Result<Self> {
            unsafe {
                let job_handle = CreateJobObjectW(null(), null());
                if job_handle.is_null() {
                    return Err(io::Error::last_os_error());
                }
                let job = OwnedHandle::from_raw_handle(job_handle as RawHandle);
                let mut limits: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = zeroed();
                limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
                let configured = SetInformationJobObject(
                    job.as_raw_handle() as HANDLE,
                    JobObjectExtendedLimitInformation,
                    &limits as *const _ as *const _,
                    size_of::<JOBOBJECT_EXTENDED_LIMIT_INFORMATION>() as u32,
                );
                if configured == 0 {
                    return Err(io::Error::last_os_error());
                }

                let process_handle = OpenProcess(
                    PROCESS_SET_QUOTA | PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION,
                    0,
                    pid,
                );
                if process_handle.is_null() {
                    return Err(io::Error::last_os_error());
                }
                let process = OwnedHandle::from_raw_handle(process_handle as RawHandle);
                let assigned = AssignProcessToJobObject(
                    job.as_raw_handle() as HANDLE,
                    process.as_raw_handle() as HANDLE,
                );
                if assigned == 0 {
                    return Err(io::Error::last_os_error());
                }
                Ok(Self { _job: job })
            }
        }
    }
}

#[cfg(not(windows))]
mod platform {
    use std::io;

    pub struct ProcessTreeGuard;

    impl ProcessTreeGuard {
        pub fn attach(_pid: u32) -> io::Result<Self> {
            Ok(Self)
        }
    }
}

pub(crate) use platform::ProcessTreeGuard;

#[cfg(test)]
mod tests {
    #[cfg(not(windows))]
    #[test]
    fn no_op_guard_is_constructible_on_non_windows() {
        let guard = super::ProcessTreeGuard::attach(std::process::id()).expect("attach guard");
        drop(guard);
    }

    #[cfg(windows)]
    #[test]
    fn closing_the_job_reaps_a_windows_descendant_tree() {
        use std::{
            io::BufRead,
            os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle, RawHandle},
            process::{Child, Command, Stdio},
            thread,
            time::Duration,
        };

        use windows_sys::Win32::{
            Foundation::HANDLE,
            System::Threading::{
                GetExitCodeProcess, OpenProcess, PROCESS_QUERY_LIMITED_INFORMATION,
            },
        };

        struct ChildCleanup(Option<Child>);

        impl Drop for ChildCleanup {
            fn drop(&mut self) {
                if let Some(mut child) = self.0.take() {
                    let _ = child.kill();
                    let _ = child.wait();
                }
            }
        }

        fn is_running(pid: u32) -> bool {
            const STILL_ACTIVE: u32 = 259;
            let handle = unsafe { OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, pid) };
            if handle.is_null() {
                return false;
            }
            let process = unsafe { OwnedHandle::from_raw_handle(handle as RawHandle) };
            let mut exit_code = 0;
            unsafe {
                GetExitCodeProcess(
                    process.as_raw_handle() as HANDLE,
                    &mut exit_code as *mut u32,
                ) != 0
                    && exit_code == STILL_ACTIVE
            }
        }

        let script = "$null = Start-Sleep -Milliseconds 1000; $child = Start-Process -FilePath powershell.exe -ArgumentList '-NoProfile','-NonInteractive','-Command','Start-Sleep -Seconds 60' -WindowStyle Hidden -PassThru; $child.Id; Wait-Process -Id $child.Id";
        let parent = Command::new("powershell.exe")
            .args(["-NoProfile", "-NonInteractive", "-Command", script])
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .expect("spawn powershell parent");
        let parent_pid = parent.id();
        let guard = super::ProcessTreeGuard::attach(parent_pid).expect("attach job object");
        let mut cleanup = ChildCleanup(Some(parent));
        let mut line = String::new();
        std::io::BufReader::new(
            cleanup
                .0
                .as_mut()
                .expect("parent child")
                .stdout
                .take()
                .expect("parent stdout"),
        )
        .read_line(&mut line)
        .expect("read descendant pid");
        let descendant_pid = line.trim().parse::<u32>().expect("descendant pid");

        drop(guard);
        for _ in 0..100 {
            if !is_running(parent_pid) && !is_running(descendant_pid) {
                return;
            }
            thread::sleep(Duration::from_millis(50));
        }
        panic!("job close did not reap parent/descendant tree");
    }
}
