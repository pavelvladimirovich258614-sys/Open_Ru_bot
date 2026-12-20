import { spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { parse } from "yaml";

const ROOT = join(import.meta.dirname, "..");
const read = (path: string) => readFileSync(join(ROOT, path), "utf8");

describe("self-hosted compose files", () => {
  const compose = parse(read("compose.yaml"));
  const domain = parse(read("deploy/docker-compose.yml"));

  it("builds and runs Open_Ru_bot's own image, without an upstream image or licence key", () => {
    for (const [name, file] of [["compose.yaml", compose], ["deploy/docker-compose.yml", domain]] as const) {
      expect(file.name, name).not.toMatch(/ghcr\.io\/milind-soni/);
      expect(file.services.omb.build.context, name).toMatch(/^\.\.?$/);
      expect(file.services.omb.build.target, name).toBe("server");
      expect(file.services.omb.image, name).toBe("${OMB_IMAGE:-openrubot:local}");
      expect(file.services.omb.environment, name).not.toHaveProperty("OMB_LICENSE_KEY");
      expect(file.services.omb.environment, name).not.toHaveProperty("OMB_PHONE_RELAY");
      expect(file.services.omb.volumes, name).toContain("data:/data");
      expect(JSON.stringify(file.services.omb.healthcheck.test), name).toContain("openmausbot");
    }
    expect(compose.name).toBe("${COMPOSE_PROJECT_NAME:-openrubot}");
    expect(compose.services.omb.environment.OMB_SERVER_NAME).toBe("${OMB_SERVER_NAME:-openrubot}");
    expect(domain.services.omb.environment.OMB_PUBLIC_URL).toBe("https://${DOMAIN}");
    expect(JSON.stringify(compose)).not.toMatch(/ghcr\.io\/milind-soni|openmausbot:latest|milind-soni/);
    expect(JSON.stringify(domain)).not.toMatch(/ghcr\.io\/milind-soni|openmausbot:latest|milind-soni|OMB_LICENSE_KEY/);
    for (const example of ["deploy/.env.example", ".env.example"]) {
      const text = read(example);
      expect(text, example).not.toMatch(/ghcr\.io\/milind-soni|MausBot Relay|OMB_BASE_IMAGE|OMB_LOCAL_IMAGE/);
    }
    expect(read("deploy/.env.example")).toContain("DOMAIN=bot.example.ru");
  });

  it("keeps the local env example free of upstream image overrides", () => {
    const env = read(".env.example");
    expect(env).toContain("COMPOSE_PROJECT_NAME=openrubot");
    expect(env).toContain("OMB_IMAGE=openrubot:local");
  });
});

describe("Ubuntu systemd deployment set", () => {
  const scripts = ["lib.sh", "install-systemd.sh", "backup.sh", "restore.sh", "update.sh"];

  it("ships every script and passes bash -n", () => {
    for (const script of scripts) {
      const path = join(ROOT, "deploy/ubuntu", script);
      expect(existsSync(path), script).toBe(true);
      const result = spawnSync("bash", ["-n", path], { encoding: "utf8" });
      expect(result.status, `${script}: ${result.stderr}`).toBe(0);
    }
  });

  it("runs the server bundle as the non-root openrubot user with the data folder and MCP connectors configured", () => {
    const unit = read("deploy/ubuntu/open-ru-bot.service");
    expect(unit).toContain("User=openrubot");
    expect(unit).toContain("Group=openrubot");
    expect(unit).toContain("Environment=HOME=/var/lib/open-ru-bot");
    expect(unit).toContain("Environment=OMB_DATA_DIR=/var/lib/open-ru-bot/data");
    expect(unit).toContain("Environment=OMB_MCP_CONNECTORS_SRC=/opt/open-rubot/current/packages/mcp-connectors/src");
    expect(unit).toContain("Environment=OMB_MCP_PYTHON=/opt/open-rubot/current/.venv/bin/python");
    expect(unit).toContain("EnvironmentFile=-/etc/open-rubot/server.env");
    expect(unit).toMatch(/^ExecStart=\/usr\/bin\/node \/opt\/open-rubot\/current\/dist-server\/server-launcher\.js$/m);
    expect(unit).toContain("RestartPreventExitStatus=78");
    expect(read("deploy/ubuntu/server.env.example")).toContain("OMB_PUBLIC_URL=https://bot.example.ru");
  });

  it("puts Nginx in front of loopback only and forwards host, scheme, real client IP and SSE/WebSocket upgrades", () => {
    const nginx = read("deploy/ubuntu/nginx-open-ru-bot.conf");
    expect(nginx).toContain("proxy_pass http://127.0.0.1:8799;");
    expect(nginx).toContain("location /hooks/");
    expect(nginx).toContain("proxy_pass http://127.0.0.1:8800;");
    expect(nginx).toContain("proxy_set_header Host $host;");
    expect(nginx).toContain("proxy_set_header X-Forwarded-Proto $scheme;");
    expect(nginx).toContain("proxy_set_header X-Forwarded-For $remote_addr;");
    expect(nginx).toContain("proxy_buffering off;");
    expect(nginx).toContain("proxy_set_header Upgrade $http_upgrade;");
    expect(nginx).toContain("client_max_body_size 110m;");
    expect(nginx).not.toContain("proxy_set_header Host 127.0.0.1");
    expect(nginx).not.toMatch(/listen\s+(?!80|\[::\]:80|443|\[::\]:443)/);
  });

  it("backs up, verifies and restores with a safety copy and a rollback path in update.sh", () => {
    const backup = read("deploy/ubuntu/backup.sh");
    expect(backup).toContain("--transform=");
    expect(backup).toContain("sha256sum");
    expect(backup).toContain("extract_and_verify_archive");
    const restore = read("deploy/ubuntu/restore.sh");
    expect(restore).toContain("extract_and_verify_archive");
    expect(restore).toContain("replace_data_dir");
    expect(restore).toContain("wait_health");
    const update = read("deploy/ubuntu/update.sh");
    expect(update).toContain("rollback_to");
    expect(update).toContain("--rollback");
    expect(update).toContain("write_update_state");
    expect(update).toContain("backup.sh");
    const lib = read("deploy/ubuntu/lib.sh");
    expect(lib).toContain("PRAGMA integrity_check");
    expect(lib).toContain("switch_current");
    expect(lib).toContain("chown -R \"$SERVICE_USER:$SERVICE_USER\"");
  });

  it("documents the three modes, the HTTPS proxy, backups, updates and known limitations in Russian", () => {
    const doc = read("docs/deployment-ubuntu.md");
    for (const needle of [
      "Docker", "systemd", "Nginx", "Caddy", "certbot", "ufw", "8799", "8800",
      "install-systemd.sh", "backup.sh", "restore.sh", "update.sh", "--rollback",
      "OMB_PUBLIC_URL", "OMB_MCP_CONNECTORS_SRC", "HOSTKEY", "Timeweb", "Selectel", "REG.RU",
      "Hybrid", "Windows",
    ]) expect(doc, needle).toContain(needle);
    expect(read("wiki/Deployment.md")).toContain("deployment-ubuntu.md");
  });
});
