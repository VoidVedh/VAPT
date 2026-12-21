const express = require("express");
const app = express();

app.get("/api/fixture/health", (req, res) => {
    res.json({ status: "ok" });
});

app.post("/api/fixture/items", (req, res) => {
    res.json({ status: "created" });
});

module.exports = app;
