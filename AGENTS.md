# AutoCaster

- 优先保持无 CS2、OBS、付费服务也能运行的完整模拟赛。Mock 和 Live 严格分离。
- 外部接口先核实定义，记录来源和未验证项。禁止游戏注入、读取游戏内存或向参赛者暴露观战信息。
- 所有配置密钥从环境变量读取。不要提交本地数据、凭据、原始观战包、个人需求文档或构建产物。禁止自动开播。
- 每阶段运行 python -m unittest discover -s backend/tests -v 和前端 npm run build，更新 README.md、ARCHITECTURE.md 和 PROGRESS.md。
