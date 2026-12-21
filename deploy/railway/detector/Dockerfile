# Light Gözcü detector for the hosted demo (D-023): first stage only, ~60 MB image.
FROM node:22-alpine
WORKDIR /app
COPY deploy/railway/detector/server.js ./
# the browser model and its runner, the same files the web demo serves
COPY web/site/gozcu/gozcu.js web/site/gozcu/model.json ./
USER node
ENV PORT=8000
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1:${PORT}/health || exit 1
CMD ["node", "server.js"]
