#[cfg(windows)]
mod platform {
    use std::{
        io,
        mem::{size_of, zeroed},
        os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle, RawHandle},
        ptr::null,
    };

    use anyhow::{Context, Result};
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
        pub fn attach(pid: u32) -> Result<Self> {
            unsafe {
                let job_handle = CreateJobObjectW(null(), null());
                if job_handle.is_null() {
                    return Err(io::Error::last_os_error()).context("create MCP job object");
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
                    return Err(io::Error::last_os_error()).context("configure MCP job object");
                }

                let process_handle = OpenProcess(
                    PROCESS_SET_QUOTA | PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION,
                    0,
                    pid,
                );
                if process_handle.is_null() {
                    return Err(io::Error::last_os_error()).context("open MCP provider process");
                }
                let process = OwnedHandle::from_raw_handle(process_handle as RawHandle);
                let assigned = AssignProcessToJobObject(
                    job.as_raw_handle() as HANDLE,
                    process.as_raw_handle() as HANDLE,
                );
                if assigned == 0 {
                    return Err(io::Error::last_os_error()).context("assign MCP provider to job");
                }
                Ok(Self { _job: job })
            }
        }
    }
}

#[cfg(not(windows))]
mod platform {
    use anyhow::Result;

    pub struct ProcessTreeGuard;

    impl ProcessTreeGuard {
        pub fn attach(_pid: u32) -> Result<Self> {
            Ok(Self)
        }
    }
}

pub use platform::ProcessTreeGuard;
