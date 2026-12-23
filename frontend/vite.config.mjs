import { readFileSync } from "node:fs";
import { defineConfig } from "vite";

const read = (file) => readFileSync(new URL(file, import.meta.url), "utf8").replaceAll("\r\n", "\n").trim();
const lock = JSON.parse(read("package-lock.json")).packages;

// Include only code that reaches the browser, including Vite's injected helper.
function studioNotices() {
  return {
    name: "studio-notices",
    generateBundle(_, bundle) {
      const packages = new Set(["vite"]);
      for (const chunk of Object.values(bundle)) {
        if (chunk.type !== "chunk") continue;
        for (const id of Object.keys(chunk.modules)) {
          const name = id.replaceAll("\\", "/").split("/node_modules/").at(-1);
          if (id.includes("node_modules") && name) {
            packages.add(name.split("/").slice(0, name.startsWith("@") ? 2 : 1).join("/"));
          }
        }
      }
      const sections = ["Feedback Garden studio — third-party licenses and notices"];
      for (const name of [...packages].sort()) {
        const path = "node_modules/" + name;
        const installed = JSON.parse(read(path + "/package.json"));
        if (installed.version !== lock[path]?.version) this.error("Version mismatch for " + name);
        const heading = name + " " + installed.version + " (" + installed.license + ")";
        if (name === "vite") {
          const core = read(path + "/LICENSE.md").split("# Licenses of bundled dependencies")[0];
          sections.push(heading + " — module-preload helper\n\n" + core.trim());
        } else {
          sections.push(heading + "\n\n" + read(path + "/LICENSE"));
        }
        if (name === "lucide-react") {
          sections.push("Feather portions of Lucide (Feather v4.29.2)\n\n" + read("feather.LICENSE"));
        }
      }
      this.emitFile({ type: "asset", fileName: "THIRD_PARTY_NOTICES.txt", source: sections.join("\n\n----------------------------------------\n\n") + "\n" });
    },
  };
}

export default defineConfig({ plugins: [studioNotices()] });
