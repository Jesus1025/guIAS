// PM2: corre la app Python (FastAPI) y el puente WhatsApp (Node) juntos.
//   pm2 start ecosystem.config.js
//   pm2 logs
module.exports = {
  apps: [
    {
      name: "guias-app",
      script: "run.py",
      interpreter: "./.venv/Scripts/python.exe", // en Linux/VPS: "./.venv/bin/python"
      cwd: __dirname,
      autorestart: true,
      out_file: "./logs/app.out.log",
      error_file: "./logs/app.err.log",
    },
    {
      name: "guias-whatsapp",
      script: "index.js",
      cwd: __dirname + "/whatsapp-bridge",
      autorestart: true,
      env: {
        BRIDGE_PORT: "8191",
        API_URL: "http://localhost:8190",
        WHATSAPP_BRIDGE_TOKEN: "cambia-este-token-compartido",
      },
      out_file: "../logs/whatsapp.out.log",
      error_file: "../logs/whatsapp.err.log",
    },
  ],
};
