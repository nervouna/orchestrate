// Drives the extension the way Pi does (session_start / tool calls / session_shutdown) with a fake
// `pi` handle and a fake worker binary. Needs Pi installed globally (npm i -g
// @earendil-works/pi-coding-agent); skipped otherwise.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";
import test from "node:test";

const HERE = path.dirname(new URL(import.meta.url).pathname);

function findPi() {
	try {
		const root = execFileSync("npm", ["root", "-g"], { encoding: "utf8" }).trim();
		const pkg = path.join(root, "@earendil-works", "pi-coding-agent");
		return fs.existsSync(path.join(pkg, "package.json")) ? pkg : undefined;
	} catch {
		return undefined;
	}
}

const PI = findPi();

function setupSandbox() {
	const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "orchestrate-runtime-")));
	const modules = path.join(root, "node_modules");
	fs.mkdirSync(path.join(modules, "@earendil-works"), { recursive: true });
	const resolveDep = (name) => [path.join(PI, "node_modules", name), path.join(PI, "..", "..", name)].find((p) => fs.existsSync(p));
	fs.symlinkSync(PI, path.join(modules, "@earendil-works", "pi-coding-agent"));
	for (const dep of ["@earendil-works/pi-ai", "@earendil-works/pi-tui", "typebox"]) {
		fs.symlinkSync(resolveDep(dep), path.join(modules, dep));
	}
	const ext = path.join(root, "ext");
	fs.mkdirSync(ext);
	for (const file of fs.readdirSync(HERE)) {
		if (/\.(ts|mjs|json)$/.test(file) && !file.endsWith(".test.mjs")) fs.copyFileSync(path.join(HERE, file), path.join(ext, file));
	}
	fs.mkdirSync(path.join(root, "scripts"));
	fs.copyFileSync(path.join(HERE, "..", "scripts", "usage.py"), path.join(root, "scripts", "usage.py"));
	const fakePi = path.join(root, "fake-pi.mjs");
	fs.writeFileSync(fakePi, `let input = "";
process.stdin.on("data", (c) => { input += c; });
process.stdin.on("end", () => {
	process.stdout.write("fake worker args=" + process.argv.slice(2).join(" ") + " first=" + input.split("\\n")[0] + "\\n");
	setTimeout(() => process.exit(0), Number(process.env.FAKE_PI_SLEEP_MS ?? 300));
});
`);
	const git = (cwd, ...args) => execFileSync("git", args, { cwd, encoding: "utf8" }).trim();
	const repo = path.join(root, "repo");
	git(root, "init", "-q", "--bare", "origin.git");
	git(root, "init", "-q", "-b", "main", "repo");
	fs.writeFileSync(path.join(repo, "a.txt"), "a\n");
	git(repo, "add", ".");
	git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "init");
	git(repo, "remote", "add", "origin", path.join(root, "origin.git"));
	git(repo, "push", "-q", "origin", "main");
	git(repo, "fetch", "-q", "origin");
	return { root, ext, repo, fakePi };
}

function fakePiApi(name) {
	const handlers = {};
	const tools = {};
	const log = [];
	let stale = false;
	const guard = () => {
		if (stale) throw new Error(`${name}: This extension ctx is stale after session replacement or reload.`);
	};
	return {
		log,
		tools,
		markStale: () => { stale = true; },
		on(event, fn) { (handlers[event] ??= []).push(fn); },
		registerTool(def) { tools[def.name] = def; },
		registerMessageRenderer() {},
		sendMessage(message, options) { guard(); log.push({ customType: message.customType, content: message.content, options }); },
		appendEntry(customType, data) { guard(); log.push({ customType, data }); },
		async emit(event, payload, ctx) {
			for (const fn of handlers[event] ?? []) await fn(payload, ctx);
		},
	};
}

const alive = (pid) => {
	try {
		process.kill(pid, 0);
		return true;
	} catch {
		return false;
	}
};

async function waitFor(predicate, ms = 15_000) {
	const end = Date.now() + ms;
	while (!predicate()) {
		if (Date.now() > end) throw new Error("timed out waiting");
		await new Promise((resolve) => setTimeout(resolve, 50));
	}
}

test("workers survive session replacement, results reach the active session, and quitting stops them", { skip: !PI && "Pi is not installed globally" }, async () => {
	const { root, ext, repo, fakePi } = setupSandbox();
	const savedArgv1 = process.argv[1];
	const savedSleep = process.env.FAKE_PI_SLEEP_MS;
	process.argv[1] = fakePi;
	const ctx = { cwd: repo, hasUI: false, sessionManager: { getBranch: () => [], getEntries: () => [] } };
	try {
		const factory = (await import(path.join(ext, "index.ts"))).default;

		const a = fakePiApi("A");
		factory(a);
		await a.emit("session_start", { reason: "startup" }, ctx);
		process.env.FAKE_PI_SLEEP_MS = "1500";
		const first = await a.tools.dispatch_worker.execute("1", { prompt: "Brief line one\nmore", branch: "7-x", issue: 7 }, undefined, undefined, ctx);
		await a.emit("session_shutdown", { reason: "reload" }, ctx);
		a.markStale();
		assert.ok(alive(first.details.job.pid), "a /reload must not kill the worker");

		const b = fakePiApi("B");
		factory(b);
		await b.emit("session_start", { reason: "reload" }, ctx);
		const running = await b.tools.list_workers.execute("2", { includeFinished: false });
		assert.match(running.content[0].text, /issue-7-r1: running/);
		await waitFor(() => b.log.some((entry) => entry.customType === "worker-result"));
		const delivered = b.log.find((entry) => entry.customType === "worker-result");
		assert.match(delivered.content, /Worker issue-7-r1 completed/);
		assert.match(delivered.content, /first=Brief line one/);
		assert.equal(a.log.length, 0);

		// A worker that exits while no session is attached is delivered by the next session_start.
		process.env.FAKE_PI_SLEEP_MS = "200";
		const second = await b.tools.dispatch_worker.execute("3", { prompt: "second", branch: "8-y", issue: 8 }, undefined, undefined, ctx);
		await b.emit("session_shutdown", { reason: "new" }, ctx);
		b.markStale();
		await waitFor(() => !alive(second.details.job.pid));
		await new Promise((resolve) => setTimeout(resolve, 200));
		const c = fakePiApi("C");
		factory(c);
		await c.emit("session_start", { reason: "new" }, ctx);
		await waitFor(() => c.log.some((entry) => entry.customType === "worker-result" && /issue-8-r1/.test(entry.content)));

		// resume_worker refuses a session recorded for another directory before spawning anything.
		const foreign = path.join(root, "foreign.jsonl");
		fs.writeFileSync(foreign, `${JSON.stringify({ type: "session", version: 3, id: "other", timestamp: "t", cwd: repo })}\n`);
		const worktree = path.join(root, "repo-worktrees", "7-x");
		await assert.rejects(
			c.tools.resume_worker.execute("4", { message: "fix", sessionId: foreign, worktreePath: worktree }, undefined, undefined, ctx),
			/belongs to .*repo, not/,
		);

		// Quitting Pi stops running workers and delivers nothing.
		process.env.FAKE_PI_SLEEP_MS = "20000";
		const third = await c.tools.dispatch_worker.execute("5", { prompt: "third", branch: "9-z", issue: 9 }, undefined, undefined, ctx);
		const before = c.log.length;
		await c.emit("session_shutdown", { reason: "quit" }, ctx);
		assert.equal(alive(third.details.job.pid), false);
		assert.equal(c.log.length, before);
	} finally {
		process.argv[1] = savedArgv1;
		if (savedSleep === undefined) delete process.env.FAKE_PI_SLEEP_MS;
		else process.env.FAKE_PI_SLEEP_MS = savedSleep;
		fs.rmSync(root, { recursive: true, force: true });
	}
});
