import { Config } from "@remotion/cli/config";
import path from "path";

Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);
// Tag the output BT.709 / limited range (what players assume for HD). Without this
// Remotion writes untagged full-range yuvj420p and players guess the matrix.
Config.setColorSpace("bt709");
Config.setPixelFormat("yuv420p");

// Ensure shared lib/ imports resolve packages from this project's node_modules
// Without this, imports like `@remotion/transitions` in lib/transitions/ fail
// because webpack resolves them relative to lib/, not the project root.
Config.overrideWebpackConfig((config) => {
  return {
    ...config,
    resolve: {
      ...config.resolve,
      modules: [
        path.resolve(__dirname, "node_modules"),
        ...(config.resolve?.modules || ["node_modules"]),
      ],
    },
  };
});
