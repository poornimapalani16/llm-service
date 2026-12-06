// Runs on Vercel at build time: writes public/config.js from the API_URL env variable.
const fs = require("fs");
const url = (process.env.API_URL || "").trim().replace(/\/+$/, "");
if (!url) {
  console.error("API_URL is not set. Add it in Vercel -> Project Settings -> Environment Variables.");
  if (process.env.VERCEL) process.exit(1);
}
fs.writeFileSync("public/config.js", "window.API_URL = " + JSON.stringify(url) + ";\n");
console.log("config.js written with API_URL =", url || "(empty)");