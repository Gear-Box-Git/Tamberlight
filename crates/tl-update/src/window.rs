//! The launcher's window: a picture, a line or two of text, a bar and a few buttons. Drawn without the graphics card,
//! so that it also opens where the game does not.

use crate::{
    draw::{self, icon, width, Face, Picture},
    system,
    work::{self, Shared, Stage, WAITING},
    Options,
};
use std::{
    collections::VecDeque,
    num::NonZeroU32,
    path::{Path, PathBuf},
    process::ExitCode,
    rc::Rc,
    sync::{atomic::Ordering::Relaxed, Arc},
    time::{Duration, Instant},
};
use tl_update::{
    install::Step,
    patience::{log_path, note, open_log},
    size,
};
use winit::{
    application::ApplicationHandler,
    dpi::{LogicalSize, PhysicalPosition},
    event::{ElementState, MouseButton, StartCause, WindowEvent},
    event_loop::{ActiveEventLoop, ControlFlow, EventLoop},
    keyboard::{Key, NamedKey},
    window::{CursorIcon, Icon, Window, WindowId},
};

const SIZE: [f32; 2] = [660., 372.];
const LEFT: f32 = 36.;
/// How wide the words may run before they reach the planet.
const ROOM: f32 = 344.;

#[derive(Clone, Copy, Debug, PartialEq)]
enum Do {
    Install,
    Folder,
    Play,
    Stop,
    Again,
    Check,
    Remove,
    Close,
    Log,
}

/// How fast it comes in, from the last few seconds.
#[derive(Default)]
struct Speed(VecDeque<(Instant, u64)>);

impl Speed {
    fn add(&mut self, done: u64) -> Option<f64> {
        let now = Instant::now();
        if self.0.back().is_some_and(|(_, last)| *last > done) {
            self.0.clear();
        }
        self.0.push_back((now, done));
        while self.0.front().is_some_and(|(t, _)| now - *t > Duration::from_secs(8)) {
            self.0.pop_front();
        }
        let (t, first) = *self.0.front()?;
        let seconds = (now - t).as_secs_f64();
        (seconds > 1.5).then(|| (done - first) as f64 / seconds)
    }
}

/// Everything that is on the window at one moment.
struct View {
    head: String,
    text: String,
    warn: bool,
    /// Something, or how far from 0 to 1.
    bar: Option<Option<f32>>,
    /// The first is the one that Enter presses.
    buttons: Vec<(&'static str, Do)>,
}

fn view(stage: &Stage, step: Step, done: u64, total: u64, speed: Option<f64>, waits: bool, folder: &Path) -> View {
    let mut v = View { head: String::new(), text: String::new(), warn: false, bar: None, buttons: Vec::new() };
    let part = (total > 0).then(|| (done as f64 / total as f64).min(1.) as f32);
    match stage {
        Stage::Setup => {
            v.head = "Install the game".into();
            v.text = format!("It goes into {} and needs about 2.5 GB there. Later updates fetch only what changed.", folder.display());
            v.buttons = vec![("Install", Do::Install)];
            if system::CAN_CHOOSE {
                v.buttons.push(("Another folder", Do::Folder));
            }
        }
        Stage::Looking => {
            v.head = "Looking for updates".into();
            v.bar = Some(None);
        }
        Stage::Updating { to, can_play } => {
            v.head = if *can_play { format!("Updating to {to}") } else { format!("Installing {to}") };
            v.bar = Some(part);
            v.text = match step {
                Step::Looking => "Reading what is in it".into(),
                Step::Comparing => "Comparing with what you have".into(),
                Step::Downloading => {
                    let mut t = format!("Downloading {} of {}", size(done), size(total));
                    if let Some(speed) = speed.filter(|s| *s > 1000.) {
                        t += &format!(", {} a second, {}", size(speed as u64), left((total - done.min(total)) as f64 / speed));
                    }
                    t
                }
                Step::Checking => "Checking every file".into(),
                Step::Swapping => "Putting it in place".into(),
            };
            if waits {
                v.text = format!("{WAITING}. This can take a minute or two.");
            }
            if step == Step::Swapping {
                v.bar = Some(None);
            } else if *can_play {
                v.buttons = vec![("Play without waiting", Do::Play)];
            } else {
                v.buttons = vec![("Stop", Do::Stop)];
            }
        }
        Stage::Ready { version } => {
            v.head = "Ready to play".into();
            v.text = if version.is_empty() { "You have the newest version.".into() } else { format!("{version} is installed, and every file was checked.") };
            v.buttons = vec![("Play", Do::Play), ("Close", Do::Close)];
        }
        Stage::Starting | Stage::Played => {
            v.head = "Starting".into();
            if waits {
                v.text = WAITING.into();
            }
        }
        Stage::Failed { why, can_play } => {
            let stopped = *why == tl_update::Error::Stopped.to_string();
            v.head = if stopped { "Not finished" } else { "That did not work" }.into();
            v.text = why.clone();
            v.warn = !stopped;
            v.buttons = vec![("Try again", Do::Again)];
            if *can_play {
                v.buttons.push(("Play", Do::Play));
                v.buttons.push(("Check files", Do::Check));
            }
            if !stopped {
                v.buttons.push(("Log", Do::Log));
            }
        }
        Stage::AskRemove => {
            v.head = "Remove Tamberlight?".into();
            v.text = format!("This deletes the game from {}. Your saved games and settings stay.", folder.display());
            v.buttons = vec![("Keep it", Do::Close), ("Remove", Do::Remove)];
        }
        Stage::Removing => {
            v.head = "Removing".into();
            v.bar = Some(None);
            if waits {
                v.text = WAITING.into();
            }
        }
        Stage::Removed => {
            v.head = "Removed".into();
            v.text = "Your saved games and settings are still on this computer.".into();
            v.buttons = vec![("Close", Do::Close)];
        }
    }
    v
}

fn left(seconds: f64) -> String {
    match seconds as u64 {
        0..60 => "less than a minute left".into(),
        60..120 => "about a minute left".into(),
        s @ 120..5400 => format!("about {} minutes left", s / 60),
        s => format!("about {} hours left", (s + 1800) / 3600),
    }
}

/// Draws it on a copy of the sky. Returns where the buttons are, in the same order.
fn draw(p: &mut Picture, v: &View, over: Option<usize>, clock: f32) -> Vec<[f32; 4]> {
    let k = p.width as f32 / SIZE[0];
    p.text("TAMBERLIGHT", [LEFT * k, 70. * k], 40. * k, 5. * k, Face::Title, draw::TITLE);
    p.fill([LEFT * k, 84. * k, 46. * k, 2. * k], draw::FILL, 0.8);
    p.text(&v.head, [LEFT * k, 146. * k], 24. * k, 0., Face::Strong, draw::TEXT);
    let small = 16. * k;
    for (i, line) in Picture::lines(&v.text, small, ROOM * k).iter().take(5).enumerate() {
        let c = if v.warn { draw::WARNING } else { draw::SECONDARY };
        p.text(line, [LEFT * k, (176. + 22. * i as f32) * k], small, 0., Face::Body, c);
    }
    if let Some(part) = v.bar {
        let (x, y, w, h) = (LEFT * k, 232. * k, ROOM * k, 6. * k);
        p.fill([x, y, w, h], draw::TEXT, 0.2);
        match part {
            Some(part) => p.fill([x, y, w * part, h], draw::FILL, 1.),
            None => {
                let at = (clock * 0.6).fract() * 1.3 - 0.3;
                let (from, to) = (at.max(0.), (at + 0.3).min(1.));
                p.fill([x + w * from, y, w * (to - from), h], draw::FILL, 1.);
            }
        }
    }
    let (mut x, mut places) = (LEFT * k, Vec::new());
    for (i, (name, _)) in v.buttons.iter().enumerate() {
        let (size, face) = (17. * k, || Face::Strong);
        let wide = width(name, size, face()) + 44. * k;
        let place = [x, 296. * k, wide, 42. * k];
        if i == 0 {
            p.fill(place, draw::FILL, if over == Some(i) { 1. } else { 0.88 });
        } else {
            p.fill(place, if over == Some(i) { draw::FILL } else { [0; 3] }, if over == Some(i) { 0.18 } else { 0.3 });
            p.frame(place, k, draw::FILL, 0.8);
        }
        p.text(name, [x + 22. * k, 323. * k], size, 0., face(), if i == 0 { draw::DARK } else { draw::TEXT });
        places.push(place);
        x += wide + 12. * k;
    }
    places
}

type Surface = softbuffer::Surface<Rc<Window>, Rc<Window>>;

struct Launcher {
    o: Arc<Options>,
    shared: Arc<Shared>,
    folder: PathBuf,
    speed: Speed,
    began: Instant,
    window: Option<(Rc<Window>, Surface)>,
    sky: Picture,
    mouse: PhysicalPosition<f64>,
    places: Vec<[f32; 4]>,
    /// Chosen with the Tab key.
    chosen: Option<usize>,
    failed: bool,
}

impl Launcher {
    fn view(&mut self) -> View {
        let p = &self.shared.progress;
        let (step, done, total) = (p.step(), p.done.load(Relaxed), p.total.load(Relaxed));
        let speed = if step == Step::Downloading { self.speed.add(done) } else { None };
        view(&self.shared.stage(), step, done, total, speed, p.waiting.load(Relaxed) > 0, &self.folder)
    }

    fn over(&self) -> Option<usize> {
        let (x, y) = (self.mouse.x as f32, self.mouse.y as f32);
        self.places.iter().position(|[px, py, w, h]| x >= *px && y >= *py && x < px + w && y < py + h)
    }

    fn paint(&mut self) {
        let v = self.view();
        let (over, clock) = (self.over().or(self.chosen), self.began.elapsed().as_secs_f32());
        let Some((window, surface)) = &mut self.window else { return };
        let to = window.inner_size();
        let (Some(w), Some(h)) = (NonZeroU32::new(to.width), NonZeroU32::new(to.height)) else { return };
        if (self.sky.width, self.sky.height) != (to.width as usize, to.height as usize) {
            self.sky = Picture::new(to.width as usize, to.height as usize);
            self.sky.sky();
        }
        let mut p = self.sky.clone();
        self.places = draw(&mut p, &v, over, clock);
        let painted = surface.resize(w, h).and_then(|()| surface.buffer_mut()).and_then(|mut b| {
            b.copy_from_slice(&p.dots);
            b.present()
        });
        if let Err(e) = painted {
            eprintln!("could not draw: {e}");
        }
    }

    fn press(&mut self, which: usize, on: &ActiveEventLoop) {
        let Some((_, what)) = self.view().buttons.get(which).copied() else { return };
        self.chosen = None;
        let stop = &self.shared.progress.stop;
        match what {
            Do::Again if self.o.uninstall => work::remove(self.o.clone(), self.shared.clone()),
            Do::Install | Do::Again => work::go(self.o.clone(), self.shared.clone(), self.folder.clone(), self.o.check),
            Do::Check => work::go(self.o.clone(), self.shared.clone(), self.folder.clone(), true),
            Do::Folder => {
                if let Some(f) = system::choose_folder() {
                    // A folder of its own, whatever was chosen.
                    self.folder = if f.ends_with("Tamberlight") { f } else { f.join("Tamberlight") };
                }
            }
            Do::Play if matches!(self.shared.stage(), Stage::Updating { .. }) => {
                self.shared.play_now.store(true, Relaxed);
                stop.store(true, Relaxed);
            }
            Do::Play => work::only_play(&self.o, self.shared.clone(), self.folder.clone()),
            Do::Stop => stop.store(true, Relaxed),
            Do::Remove => work::remove(self.o.clone(), self.shared.clone()),
            Do::Close => on.exit(),
            Do::Log => {
                if let Some(log) = log_path() {
                    system::show(&log);
                }
            }
        }
    }
}

impl ApplicationHandler for Launcher {
    fn resumed(&mut self, on: &ActiveEventLoop) {
        if self.window.is_some() {
            return;
        }
        let (picture, solid) = icon(64);
        let dots = picture.dots.iter().zip(solid).flat_map(|(d, a)| [(d >> 16) as u8, (d >> 8) as u8, *d as u8, a]).collect();
        let looks = Window::default_attributes()
            .with_title("Tamberlight")
            .with_inner_size(LogicalSize::new(SIZE[0], SIZE[1]))
            .with_resizable(false)
            .with_window_icon(Icon::from_rgba(dots, 64, 64).ok());
        let made = on.create_window(looks).map_err(|e| e.to_string()).and_then(|window| {
            let window = Rc::new(window);
            let context = softbuffer::Context::new(window.clone()).map_err(|e| e.to_string())?;
            let surface = softbuffer::Surface::new(&context, window.clone()).map_err(|e| e.to_string())?;
            Ok((window, surface))
        });
        match made {
            Ok(w) => self.window = Some(w),
            Err(e) => {
                no_window(&self.o, &e);
                self.failed = true;
                on.exit();
            }
        }
    }

    fn new_events(&mut self, on: &ActiveEventLoop, _: StartCause) {
        let stage = self.shared.stage();
        if stage == Stage::Played {
            return on.exit();
        }
        if let Some((window, _)) = &self.window {
            window.set_visible(stage != Stage::Starting || self.shared.progress.waiting.load(Relaxed) > 0);
            window.request_redraw();
        }
        on.set_control_flow(ControlFlow::WaitUntil(Instant::now() + Duration::from_millis(50)));
    }

    fn window_event(&mut self, on: &ActiveEventLoop, _: WindowId, event: WindowEvent) {
        match event {
            WindowEvent::RedrawRequested => self.paint(),
            // Whatever has arrived stays for next time. In the middle of a swap the next start finishes it.
            WindowEvent::CloseRequested => on.exit(),
            WindowEvent::CursorMoved { position, .. } => {
                self.mouse = position;
                let shape = if self.over().is_some() { CursorIcon::Pointer } else { CursorIcon::Default };
                if let Some((window, _)) = &self.window {
                    window.set_cursor(shape);
                }
            }
            WindowEvent::MouseInput { state: ElementState::Released, button: MouseButton::Left, .. } => {
                if let Some(i) = self.over() {
                    self.press(i, on);
                }
            }
            WindowEvent::KeyboardInput { event, .. } if event.state == ElementState::Pressed && !event.repeat => match event.logical_key {
                Key::Named(NamedKey::Tab) => self.chosen = Some(self.chosen.map_or(0, |c| c + 1) % self.places.len().max(1)),
                Key::Named(NamedKey::Enter | NamedKey::Space) => self.press(self.chosen.unwrap_or(0), on),
                Key::Named(NamedKey::Escape) => on.exit(),
                _ => {}
            },
            _ => {}
        }
    }
}

/// Without a window nobody sees what we print, so Windows says it for us.
fn no_window(o: &Options, why: &str) {
    open_log(&o.home.root);
    note(&format!("no window: {why}"));
    eprintln!("no window: {why}");
    let log = log_path().map(|l| format!(" What went wrong is in {}.", l.display())).unwrap_or_default();
    system::tell(&format!(
        "The installer could not open its window. Restart the computer and try again, or use the plain zip from the release page, which needs no installer.{log}"
    ));
}

pub fn run(o: Options) -> ExitCode {
    let o = Arc::new(o);
    let folder = o.home.root.clone();
    let shared = Shared::new(match (o.uninstall, o.setup) {
        (true, _) => Stage::AskRemove,
        (_, true) => Stage::Setup,
        _ => Stage::Looking,
    });
    // On a Linux without the usual libraries for windows this panics, and the terminal does as well.
    let events = match std::panic::catch_unwind(EventLoop::new) {
        Ok(Ok(e)) => e,
        why => {
            no_window(&o, &format!("{:?}", why.map(|e| e.err()).ok().flatten()));
            return work::in_terminal(&o);
        }
    };
    if shared.stage() == Stage::Looking {
        work::go(o.clone(), shared.clone(), folder.clone(), o.check);
    }
    let mut launcher = Launcher {
        o,
        shared,
        folder,
        speed: Speed::default(),
        began: Instant::now(),
        window: None,
        sky: Picture::new(0, 0),
        mouse: PhysicalPosition::new(-1., -1.),
        places: Vec::new(),
        chosen: None,
        failed: false,
    };
    // The thread that works says nothing more after such a fault, and the window would wait for ever.
    let (seen, usual) = (launcher.shared.clone(), std::panic::take_hook());
    std::panic::set_hook(Box::new(move |why| {
        note(&format!("a fault of our own: {why}"));
        usual(why);
        seen.show(Stage::Failed { why: "The installer itself has a fault. Please send us its log.".into(), can_play: false });
    }));
    match events.run_app(&mut launcher) {
        Ok(()) if !launcher.failed => ExitCode::SUCCESS,
        Ok(()) => ExitCode::FAILURE,
        Err(e) => {
            eprintln!("{e}");
            ExitCode::FAILURE
        }
    }
}

/// Every state, drawn as the window draws it, and the icon.
pub fn pictures(out: &Path) -> ExitCode {
    let long = PathBuf::from(if cfg!(windows) { r"C:\Users\Somebody\AppData\Local\Programs\Tamberlight" } else { "/home/somebody/.local/share/Tamberlight" });
    let up = |can_play| Stage::Updating { to: "test-7".into(), can_play };
    let why = tl_update::Error::Space { need: 2_100_000_000, have: 900_000_000 }.to_string();
    let held = tl_update::Error::Held("tamberlight-server.exe".into()).to_string();
    let blocked = tl_update::Error::Refused("tamberlight-server.exe".into()).to_string();
    let disk = tl_update::Error::Disk(format!("{}: Access is denied. (os error 5)", long.join("game-next").join("tamberlight-server.exe").display())).to_string();
    let crash = "Tamberlight closed by itself. It needs a graphics card with Vulkan: try the newest driver from the card's maker, or let Check files look for damage.";
    let states = [
        ("setup", Stage::Setup, Step::Looking, 0),
        ("looking", Stage::Looking, Step::Looking, 0),
        ("installing", up(false), Step::Downloading, 412_000_000),
        ("updating", up(true), Step::Downloading, 812_000_000),
        ("checking", up(true), Step::Checking, 200_000_000),
        ("ready", Stage::Ready { version: "test-7".into() }, Step::Swapping, 0),
        ("stopped", Stage::Failed { why: tl_update::Error::Stopped.to_string(), can_play: false }, Step::Looking, 0),
        ("no-room", Stage::Failed { why, can_play: false }, Step::Looking, 0),
        ("held", Stage::Failed { why: held, can_play: true }, Step::Looking, 0),
        ("blocked", Stage::Failed { why: blocked, can_play: false }, Step::Looking, 0),
        ("disk", Stage::Failed { why: disk, can_play: false }, Step::Looking, 0),
        ("waiting", up(false), Step::Checking, 300_000_000),
        ("crashed", Stage::Failed { why: crash.into(), can_play: true }, Step::Looking, 0),
        ("remove", Stage::AskRemove, Step::Looking, 0),
        ("removed", Stage::Removed, Step::Looking, 0),
    ];
    let save = |name: String, p: &Picture, seen: &dyn Fn(usize) -> u8| std::fs::write(out.join(name), p.png(seen));
    let all = || -> std::io::Result<()> {
        for scale in [1., 1.5] {
            let mut sky = Picture::new((SIZE[0] * scale) as usize, (SIZE[1] * scale) as usize);
            sky.sky();
            for (name, stage, step, done) in &states {
                let mut p = sky.clone();
                let v = view(stage, *step, *done, 860_000_000, Some(11_300_000.), *name == "waiting", &long);
                let places = draw(&mut p, &v, None, 0.5);
                if places.iter().any(|[x, _, w, _]| x + w > p.width as f32) {
                    return Err(std::io::Error::other(format!("a button of {name} is outside the window")));
                }
                save(format!("{name}-{scale}.png"), &p, &|_| 255)?;
            }
        }
        for side in [16, 32, 48, 256] {
            let (p, solid) = icon(side);
            save(format!("icon-{side}.png"), &p, &|i| solid[i])?;
        }
        Ok(())
    };
    match all() {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("{e}");
            ExitCode::FAILURE
        }
    }
}
