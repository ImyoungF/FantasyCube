# FantasyCube 1.0.0 迁移包

- `FantasyCube-1.0.0.tar.gz`：可公开传输的项目源码、测试、文档、部署脚本和已构建前端。
- `FantasyCube-1.0.0-private.tar.gz.enc`：加密的本机与生产环境私密配置快照。此文件不会包含在公开包中。
- `FantasyCube-1.0.0.SHA256`：两个迁移包的完整性校验值。

私密包的密码不保存在项目或迁移包内。获得授权后，使用以下命令解密；其中的密码由项目所有者单独提供：

```sh
openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -md sha256 \
  -in FantasyCube-1.0.0-private.tar.gz.enc \
  -out FantasyCube-1.0.0-private.tar.gz
tar -xzf FantasyCube-1.0.0-private.tar.gz
```

解密得到的内容仅限项目所有者授权的智能体或维护人员读取，不得提交到版本库、公开传输或上传到第三方服务。
