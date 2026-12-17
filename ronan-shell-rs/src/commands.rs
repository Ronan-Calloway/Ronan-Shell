use crate::telemetry::MediaCmd;

#[derive(Debug, Clone)]
pub enum UiCommand {
    Media(MediaCmd),
    ToggleEdgeDrawer,
    CloseEdgeDrawer,
    SetHandheld(bool),
    ToggleHandheld,
    ToggleHandheldHome,
    HideHandheldHome,
    SelectHandheldTab(usize),
    SelectHandheldGame(usize),
    LaunchHandheldGame(usize),
    None,
}
