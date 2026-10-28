//! Windows resume callback only increments an atomic; async work remains in Host.
use std::sync::{
    atomic::{AtomicU64, Ordering},
    Arc,
};
use windows_sys::Win32::{
    System::Power::{
        PowerRegisterSuspendResumeNotification, PowerUnregisterSuspendResumeNotification,
        DEVICE_NOTIFY_SUBSCRIBE_PARAMETERS,
    },
    UI::WindowsAndMessaging::{
        DEVICE_NOTIFY_CALLBACK, PBT_APMRESUMEAUTOMATIC, PBT_APMRESUMESUSPEND,
    },
};

pub(crate) struct WakeNotification {
    handle: usize,
    context: usize,
}

unsafe extern "system" fn callback(
    context: *const core::ffi::c_void,
    event: u32,
    _: *const core::ffi::c_void,
) -> u32 {
    if event == PBT_APMRESUMEAUTOMATIC || event == PBT_APMRESUMESUSPEND {
        // Registration owns this Arc until unregister has completed.
        let counter = unsafe { &*(context as *const Arc<AtomicU64>) };
        counter.fetch_add(1, Ordering::Release);
    }
    0
}

impl WakeNotification {
    pub fn register(counter: Arc<AtomicU64>) -> Option<Self> {
        let context = Box::into_raw(Box::new(counter));
        let mut params = DEVICE_NOTIFY_SUBSCRIBE_PARAMETERS {
            Callback: Some(callback),
            Context: context.cast(),
        };
        let mut handle = core::ptr::null_mut();
        let result = unsafe {
            PowerRegisterSuspendResumeNotification(
                DEVICE_NOTIFY_CALLBACK,
                (&mut params as *mut DEVICE_NOTIFY_SUBSCRIBE_PARAMETERS).cast(),
                &mut handle,
            )
        };
        if result != 0 {
            unsafe {
                drop(Box::from_raw(context));
            }
            return None;
        }
        Some(Self {
            handle: handle as usize,
            context: context as usize,
        })
    }
}

impl Drop for WakeNotification {
    fn drop(&mut self) {
        // A failed unregister leaves the context alive for any possible late callback.
        if unsafe { PowerUnregisterSuspendResumeNotification(self.handle as _) } == 0 {
            unsafe {
                drop(Box::from_raw(self.context as *mut Arc<AtomicU64>));
            }
        }
    }
}
