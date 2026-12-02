fn main() -> std::process::ExitCode {
    let command = std::env::args_os().nth(1);
    #[cfg(windows)]
    if command.as_deref() == Some(std::ffi::OsStr::new(execution_runner::server::SERVER_ARG)) {
        return match execution_runner::server::run() {
            Ok(()) => std::process::ExitCode::SUCCESS,
            Err(_) => {
                eprintln!("Could not start the private execution service.");
                std::process::ExitCode::FAILURE
            }
        };
    }
    #[cfg(windows)]
    if command.as_deref() == Some(std::ffi::OsStr::new(execution_runner::mxc::HELPER_ARG)) {
        execution_runner::mxc::run_main();
    }

    if command.as_deref()
        == Some(std::ffi::OsStr::new(
            execution_runner::filesystem::HELPER_ARG,
        ))
    {
        return match execution_runner::filesystem::run_helper(
            std::io::stdin().lock(),
            std::io::stdout().lock(),
        ) {
            Ok(()) => std::process::ExitCode::SUCCESS,
            Err(error) => {
                if let Some(io) = error.downcast_ref::<std::io::Error>() {
                    eprintln!("File operation failed ({:?}).", io.kind());
                } else {
                    eprintln!("File operation could not be completed.");
                }
                std::process::ExitCode::FAILURE
            }
        };
    }

    if command.as_deref() == Some(std::ffi::OsStr::new("--print-contract")) {
        let schema = execution_runner::protocol::export_schema();
        match serde_json::to_string_pretty(&schema) {
            Ok(json) => {
                println!("{json}");
                return std::process::ExitCode::SUCCESS;
            }
            Err(_) => eprintln!("could not export execution contract"),
        }
    } else {
        eprintln!("unsupported execution runner invocation");
    }
    std::process::ExitCode::FAILURE
}
