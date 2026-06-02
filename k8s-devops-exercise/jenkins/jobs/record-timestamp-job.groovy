// Jenkins Job DSL script
// Creates a pipeline job that:
//   * Runs every 5 minutes (cron: H/5 * * * *)
//   * Launches a dynamic Kubernetes worker pod (postgres-client container)
//   * Inserts the current date/time into the PostgreSQL "run_log" table
//
// The DB credentials are mounted from the "postgres-credentials" secret that
// lives in the jenkins-workers namespace.

pipelineJob('record-timestamp-to-postgres') {
    description('Every 5 minutes, spin up a worker pod that records the current timestamp into PostgreSQL.')

    triggers {
        cron('H/5 * * * *')
    }

    definition {
        cps {
            sandbox(true)
            script('''
pipeline {
    agent {
        kubernetes {
            namespace 'jenkins-workers'
            yaml """
apiVersion: v1
kind: Pod
metadata:
  labels:
    jenkins: agent
    job: record-timestamp
spec:
  containers:
    - name: postgres-client
      image: postgres:16-alpine
      command:
        - cat
      tty: true
      env:
        - name: PGPASSWORD
          valueFrom:
            secretKeyRef:
              name: postgres-credentials
              key: password
        - name: PGUSER
          valueFrom:
            secretKeyRef:
              name: postgres-credentials
              key: username
        - name: PGDATABASE
          valueFrom:
            secretKeyRef:
              name: postgres-credentials
              key: database
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 250m
          memory: 128Mi
"""
        }
    }
    stages {
        stage('Record Timestamp') {
            steps {
                container('postgres-client') {
                    sh """
                        psql -h postgresql.devops.svc.cluster.local -p 5432 \\
                             -c "INSERT INTO run_log (run_time, source) VALUES (now(), 'jenkins-worker-\\${BUILD_NUMBER}');"
                        echo "Inserted timestamp. Recent rows:"
                        psql -h postgresql.devops.svc.cluster.local -p 5432 \\
                             -c "SELECT * FROM run_log ORDER BY id DESC LIMIT 5;"
                    """
                }
            }
        }
    }
}
            '''.stripIndent())
        }
    }
}
