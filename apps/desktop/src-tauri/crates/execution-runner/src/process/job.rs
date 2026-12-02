//! Windows Job ownership adapted from the desktop process-tree supervisor.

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
            AssignProcessToJobObject, CreateJobObjectW, JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
            JOBOBJECT_EXTENDED_LIMIT_INFORMATION, JobObjectExtendedLimitInformation,
            SetInformationJobObject,
        },
        Threading::{
            OpenProcess, PROCESS_QUERY_LIMITED_INFORMATION, PROCESS_SET_QUOTA, PROCESS_TERMINATE,
        },
    },
};

use windows_sys::Win32::System::{
    Diagnostics::ToolHelp::{
        CreateToolhelp32Snapshot, TH32CS_SNAPTHREAD, THREADENTRY32, Thread32First, Thread32Next,
    },
    Threading::{OpenThread, ResumeThread, THREAD_SUSPEND_RESUME},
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

    pub fn attach_and_resume(pid: u32) -> io::Result<Self> {
        let guard = Self::attach(pid)?;
        unsafe {
            let snapshot_handle = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
            if snapshot_handle == windows_sys::Win32::Foundation::INVALID_HANDLE_VALUE {
                return Err(io::Error::last_os_error());
            }
            let snapshot = OwnedHandle::from_raw_handle(snapshot_handle as RawHandle);
            let mut entry: THREADENTRY32 = zeroed();
            entry.dwSize = size_of::<THREADENTRY32>() as u32;
            let mut found = false;
            let mut has_entry = Thread32First(snapshot.as_raw_handle() as HANDLE, &mut entry) != 0;
            while has_entry {
                if entry.th32OwnerProcessID == pid {
                    let thread_handle = OpenThread(THREAD_SUSPEND_RESUME, 0, entry.th32ThreadID);
                    if thread_handle.is_null() {
                        return Err(io::Error::last_os_error());
                    }
                    let thread = OwnedHandle::from_raw_handle(thread_handle as RawHandle);
                    if ResumeThread(thread.as_raw_handle() as HANDLE) == u32::MAX {
                        return Err(io::Error::last_os_error());
                    }
                    found = true;
                }
                has_entry = Thread32Next(snapshot.as_raw_handle() as HANDLE, &mut entry) != 0;
            }
            if !found {
                return Err(io::Error::new(
                    io::ErrorKind::NotFound,
                    "suspended process thread not found",
                ));
            }
        }
        Ok(guard)
    }
}
