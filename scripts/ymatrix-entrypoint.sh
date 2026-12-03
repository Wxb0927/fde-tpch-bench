#!/bin/bash
# YMatrix 容器入口：sshd（单机部署的 ssh-keyscan/本机 SSH 需要）+ supervisord（MXUI/deployer）。
set -e

set -a
. /etc/default/matrixdb5
set +a

mkdir -p "$MXLOGDIR" /var/run /run/sshd

# --- sshd：部署器 create_user_and_directories 步骤要 ssh-keyscan/本机 ssh ---
if [ ! -f /root/.ssh/id_rsa ]; then
  mkdir -p /root/.ssh
  ssh-keygen -t rsa -N "" -f /root/.ssh/id_rsa -q
fi
grep -qf /root/.ssh/id_rsa.pub /root/.ssh/authorized_keys 2>/dev/null || \
  cat /root/.ssh/id_rsa.pub >> /root/.ssh/authorized_keys
chmod 700 /root/.ssh && chmod 600 /root/.ssh/authorized_keys
grep -q "^PermitRootLogin" /etc/ssh/sshd_config && \
  sed -i "s/^PermitRootLogin.*/PermitRootLogin yes/" /etc/ssh/sshd_config || \
  echo "PermitRootLogin yes" >> /etc/ssh/sshd_config
grep -q "^PubkeyAuthentication" /etc/ssh/sshd_config || echo "PubkeyAuthentication yes" >> /etc/ssh/sshd_config
/usr/sbin/sshd
echo "[entrypoint] sshd started"

# --- supervisord（MXUI :8240, grpc :4617）---
echo "[entrypoint] MXHOME=$MXHOME conf=$MX_SUPERVISOR_CONF"
PATH="$MXHOME/bin:$PATH" exec "$MXHOME/bin/supervisord" -c "$MX_SUPERVISOR_CONF"
