-- Add the per-user executable directory to Hyprland and its child processes.
-- Loaded before compositor initialization; no machine-specific username is stored.
do
    local home = os.getenv("HOME")
    if home and home ~= "" then
        local local_bin = home .. "/.local/bin"
        local current_path = os.getenv("PATH") or ""
        local entries = {}

        for entry in string.gmatch(current_path .. ":", "([^:]*):") do
            if entry ~= "" and entry ~= local_bin then
                table.insert(entries, entry)
            end
        end

        local new_path = local_bin
        if #entries > 0 then
            new_path = new_path .. ":" .. table.concat(entries, ":")
        end

        hl.env("PATH", new_path)
    end
end

-- Propagate the finalized PATH to D-Bus and systemd user activation environments.
hl.on("hyprland.start", function()
    hl.exec_cmd("dbus-update-activation-environment --systemd PATH")
end)
