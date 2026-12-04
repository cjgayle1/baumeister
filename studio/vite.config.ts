import { defineConfig } from "vite";

export default defineConfig({
  plugins: [{
    name: "normalize-license-line-endings",
    generateBundle: {
      order: "post",
      handler(_options, bundle) {
        const notice = bundle["licenses.md"];
        if (notice?.type === "asset" && typeof notice.source === "string") {
          notice.source = notice.source.replace(/\r\n?/g, "\n");
        }
      },
    },
  }],
  resolve: { dedupe: ["deepslate"] },
  build: {
    outDir: "../src/baumeister/studio/web",
    emptyOutDir: true,
    license: { fileName: "licenses.md" },
  },
});
