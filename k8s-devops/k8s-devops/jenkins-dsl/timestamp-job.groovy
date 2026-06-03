// Job DSL: launches a dynamic Kubernetes worker pod every 5 minutes.
// The pod records the current date/time into PostgreSQL.
pipelineJob('timestamp-recorder') {
    description('Spawns a dynamic k8s agent that writes the current timestamp into PostgreSQL.')
    triggers {
        cron('H/5 * * * *')   // every 5 minutes
    }
    definition {
        cps {
            sandbox(true)
            script('''
pipeline {
    agent {
        kubernetes {
            // Dynamic worker pod scheduled into the shared "ci" namespace
            cloud 'kubernetes'
            namespace 'ci'
            yaml """
apiVersion: v1
kind: Pod
metadata:
  labels:
    job: timestamp-recorder
spec:
  containers:
  - name: psql
    image: postgres:16-alpine
    command: ["cat"]
    tty: true
    env:
    - name: PGPASSWORD
      valueFrom:
        secretKeyRef:
          name: postgres-secret
          key: password
"""
        }
    }
    stages {
        stage('Record timestamp') {
            steps {
                container('psql') {
                    sh \'\'\'
                      psql -h postgresql.data.svc.cluster.local -U jenkins -d jenkinsdb \\
                        -c "CREATE TABLE IF NOT EXISTS run_log (id SERIAL PRIMARY KEY, ran_at TIMESTAMPTZ DEFAULT now());" \\
                        -c "INSERT INTO run_log DEFAULT VALUES RETURNING *;"
                    \'\'\'
                }
            }
        }
    }
}
            '''.stripIndent())
        }
    }
}
