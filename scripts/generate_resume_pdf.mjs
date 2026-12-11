#!/usr/bin/env node
/**
 * 从已构建的站点生成简历 PDF。
 *
 * 依赖：
 *   - Node.js 22+（使用内置 fetch / WebSocket）
 *   - 本机 Chrome / Chromium（或 Playwright 缓存的 Chromium）
 *   - Python 3 + PyMuPDF（临时静态文件服务、设置 PDF 只读权限）
 *
 * 用法：
 *   ./scripts/build_site.sh
 *   node scripts/generate_resume_pdf.mjs
 *
 * 可选参数：
 *   --out <path>     输出 PDF，默认 Orz/static/resume/wangzhizhou-resume.pdf
 *   --route <path>   简历页面路径，默认 /resume/
 *   --chrome <path>  指定 Chrome / Chromium 可执行文件
 */

import { spawn } from "node:child_process";
import fs from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const PUBLIC_DIR = path.join(ROOT, "Orz", "public");
const DEFAULT_OUT = path.join(
  ROOT,
  "Orz",
  "static",
  "resume",
  "wangzhizhou-resume.pdf",
);

const args = parseArgs(process.argv.slice(2));
if (args.help) {
  printUsage();
  process.exit(0);
}

const route = args.route || "/resume/";
const outFile = path.resolve(args.out || DEFAULT_OUT);
const chromePath = args.chrome || findChrome();

if (!fs.existsSync(path.join(PUBLIC_DIR, "resume", "index.html"))) {
  console.error("找不到 Orz/public/resume/index.html，请先运行 ./scripts/build_site.sh");
  process.exit(1);
}

if (!chromePath) {
  console.error("未找到 Chrome / Chromium，请通过 --chrome 或 CHROMIUM_PATH 指定路径。");
  process.exit(1);
}

let server;
let chrome;
let profileDir;

function cleanup() {
  if (chrome && !chrome.killed) chrome.kill("SIGKILL");
  if (server && !server.killed) server.kill("SIGTERM");
  if (profileDir) {
    try {
      fs.rmSync(profileDir, {
        recursive: true,
        force: true,
        maxRetries: 3,
        retryDelay: 100,
      });
    } catch {
      // Chrome 退出时可能仍持有临时目录中的文件，清理失败不影响 PDF 产物。
    }
  }
}

process.on("SIGINT", () => {
  cleanup();
  process.exit(130);
});
process.on("SIGTERM", () => {
  cleanup();
  process.exit(143);
});

try {
  await main();
  cleanup();
} catch (error) {
  cleanup();
  console.error(error instanceof Error ? error.message : error);
  process.exit(1);
}

async function main() {
  const serverPort = await getFreePort();
  server = spawn(
    "python3",
    [
      "-m",
      "http.server",
      String(serverPort),
      "--bind",
      "127.0.0.1",
      "--directory",
      PUBLIC_DIR,
    ],
    { stdio: "ignore" },
  );

  const pageUrl = `http://127.0.0.1:${serverPort}${route}`;
  await waitFor(async () => {
    const response = await fetch(pageUrl);
    return response.ok;
  }, 10000, `临时静态服务启动超时：${pageUrl}`);

  const debugPort = await getFreePort();
  profileDir = fs.mkdtempSync(path.join(os.tmpdir(), "resume-pdf-chrome-"));
  chrome = spawn(
    chromePath,
    [
      "--headless=new",
      "--disable-gpu",
      "--no-sandbox",
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-extensions",
      `--remote-debugging-port=${debugPort}`,
      `--user-data-dir=${profileDir}`,
      "about:blank",
    ],
    { stdio: "ignore" },
  );

  const version = await waitFor(async () => {
    const response = await fetch(`http://127.0.0.1:${debugPort}/json/version`);
    return response.ok ? response.json() : null;
  }, 15000, "Chrome 调试端口启动超时");

  const targetResponse = await fetch(
    `http://127.0.0.1:${debugPort}/json/new?${encodeURIComponent(pageUrl)}`,
    { method: "PUT" },
  );
  if (!targetResponse.ok) {
    throw new Error(`无法创建浏览器页面：HTTP ${targetResponse.status}`);
  }
  const target = await targetResponse.json();

  const client = await createCdpClient(target.webSocketDebuggerUrl);
  try {
    await client.send("Page.enable");
    await client.send("Runtime.enable");
    await client.send("Page.navigate", { url: pageUrl });
    await client.waitForEvent("Page.loadEventFired", 15000);
    await client.send("Runtime.evaluate", {
      expression: "document.fonts.ready",
      awaitPromise: true,
    });
    await sleep(600);

    // 网页上折叠的细节必须在 PDF 中展开，否则技术方案会被漏印
    await client.send("Runtime.evaluate", {
      expression:
        "document.querySelectorAll('details').forEach(function (d) { d.open = true; });",
    });
    await sleep(300);

    const { data } = await client.send("Page.printToPDF", {
      printBackground: true,
      preferCSSPageSize: true,
    });

    fs.mkdirSync(path.dirname(outFile), { recursive: true });
    fs.writeFileSync(outFile, Buffer.from(data, "base64"));
    await protectPdf(outFile);

    const relativeOut = path.relative(ROOT, outFile);
    const sizeKB = fs.statSync(outFile).size / 1024;
    console.log(
      `==> 已生成 PDF：${relativeOut.startsWith("..") ? outFile : relativeOut}（${sizeKB.toFixed(0)} KB）`,
    );
    if (sizeKB > 500) {
      console.warn(
        "    提示：PDF 超过 500 KB。常见原因是打印样式里新增了字号档位——" +
          "Chrome 会按字号拆分字体子集，档位越多体积越大。",
      );
    }
    console.log(`    页面：${pageUrl}`);
    console.log(`    浏览器：${version.Browser || chromePath}`);
  } finally {
    client.close();
  }
}

function parseArgs(argv) {
  const result = {};
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--out") result.out = argv[++i];
    else if (arg === "--route") result.route = argv[++i];
    else if (arg === "--chrome") result.chrome = argv[++i];
    else if (arg === "--help" || arg === "-h") result.help = true;
    else {
      console.error(`未知参数：${arg}`);
      printUsage();
      process.exit(1);
    }
  }
  return result;
}

function printUsage() {
  console.log(`用法：
  node scripts/generate_resume_pdf.mjs [--out <path>] [--route <path>] [--chrome <path>]

示例：
  ./scripts/build_site.sh
  node scripts/generate_resume_pdf.mjs
  node scripts/generate_resume_pdf.mjs --out /tmp/resume.pdf`);
}

function findChrome() {
  const candidates = [];
  if (process.env.CHROMIUM_PATH) candidates.push(process.env.CHROMIUM_PATH);

  candidates.push(
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
  );

  const cacheRoots = [
    path.join(os.homedir(), "Library", "Caches", "ms-playwright"),
    path.join(os.homedir(), ".cache", "ms-playwright"),
  ];

  for (const cacheRoot of cacheRoots) {
    if (!fs.existsSync(cacheRoot)) continue;
    const dirs = fs
      .readdirSync(cacheRoot, { withFileTypes: true })
      .filter((entry) => entry.isDirectory() && entry.name.startsWith("chromium-"))
      .map((entry) => entry.name)
      .sort()
      .reverse();

    for (const dir of dirs) {
      const base = path.join(cacheRoot, dir);
      candidates.push(
        path.join(base, "chrome-mac", "Chromium.app", "Contents", "MacOS", "Chromium"),
        path.join(base, "chrome-mac-arm64", "Chromium.app", "Contents", "MacOS", "Chromium"),
        path.join(base, "chrome-linux", "chrome"),
      );
    }
  }

  return candidates.find((candidate) => {
    try {
      fs.accessSync(candidate, fs.constants.X_OK);
      return true;
    } catch {
      return false;
    }
  });
}

function getFreePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const address = server.address();
      const port = typeof address === "object" && address ? address.port : 0;
      server.close(() => resolve(port));
    });
  });
}

async function waitFor(fn, timeout, message) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    try {
      const value = await fn();
      if (value) return value;
    } catch {
      // 继续重试
    }
    await sleep(200);
  }
  throw new Error(message);
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function protectPdf(file) {
  await new Promise((resolve, reject) => {
    const child = spawn(
      "python3",
      [path.join(ROOT, "scripts", "protect_resume_pdf.py"), "--pdf", file],
      { stdio: "inherit" },
    );
    child.once("error", reject);
    child.once("exit", (code) => {
      if (code === 0) resolve();
      else reject(new Error(`PDF 只读权限处理失败，退出码 ${code}`));
    });
  });
}

async function createCdpClient(webSocketUrl) {
  const socket = new WebSocket(webSocketUrl);
  let nextId = 0;
  const pending = new Map();
  const events = [];

  socket.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      const { resolve, reject } = pending.get(message.id);
      pending.delete(message.id);
      if (message.error) reject(new Error(JSON.stringify(message.error)));
      else resolve(message.result);
      return;
    }
    if (message.method) events.push(message);
  });

  await new Promise((resolve, reject) => {
    socket.addEventListener("open", resolve, { once: true });
    socket.addEventListener("error", reject, { once: true });
  });

  function send(method, params = {}) {
    const id = (nextId += 1);
    socket.send(JSON.stringify({ id, method, params }));
    return new Promise((resolve, reject) => {
      pending.set(id, { resolve, reject });
    });
  }

  async function waitForEvent(method, timeout = 15000) {
    const start = Date.now();
    while (Date.now() - start < timeout) {
      const index = events.findIndex((event) => event.method === method);
      if (index !== -1) {
        events.splice(index, 1);
        return true;
      }
      await sleep(50);
    }
    throw new Error(`等待浏览器事件超时：${method}`);
  }

  return {
    send,
    waitForEvent,
    close() {
      socket.close();
    },
  };
}
