fn main() {
    #[cfg(windows)]
    {
        let mut res = winresource::WindowsResource::new();
        res.set_icon("assets/icon.ico");
        res.set("ProductName", "CelSuite");
        res.set("FileDescription", "CelSuite PC");
        res.set("CompanyName", "HenryJayZ");
        res.set("FileVersion", "2612.24.0");
        res.set("ProductVersion", "2612.24.0");
        res.compile().expect("winresource failed");
    }
}
