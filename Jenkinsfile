pipeline {
  agent any
  environment {
    REGISTRY = 'docker.io/YOURUSER'
    IMAGE    = "${REGISTRY}/pir-exporter"
    TAG      = "${env.BUILD_NUMBER}-${env.GIT_COMMIT?.take(7)}"
  }
  stages {
    stage('Lint & Test') {
      steps {
        dir('exporter') {
          sh '''
            python3 -m venv .venv && . .venv/bin/activate
            pip install -r requirements.txt flake8 pytest
            flake8 app.py --max-line-length=100
            pytest -q
          '''
        }
      }
    }
    stage('Build') {
      steps { sh 'docker build -t $IMAGE:$TAG -t $IMAGE:latest exporter/' }
    }
    stage('Security Scan') {
      steps { sh 'trivy image --exit-code 1 --severity HIGH,CRITICAL $IMAGE:$TAG' }
    }
    stage('Push') {
      steps {
        withCredentials([usernamePassword(credentialsId: 'dockerhub',
            usernameVariable: 'U', passwordVariable: 'P')]) {
          sh '''
            echo $P | docker login -u $U --password-stdin
            docker push $IMAGE:$TAG && docker push $IMAGE:latest
          '''
        }
      }
    }
    stage('Deploy') {
      when { branch 'main' }
      steps {
        sshagent(['server-ssh']) {
          sh '''
            scp -o StrictHostKeyChecking=no -r deploy/* ubuntu@SERVER_IP:/opt/pir/
            ssh ubuntu@SERVER_IP "cd /opt/pir && TAG=$TAG REGISTRY=$REGISTRY docker compose pull && TAG=$TAG REGISTRY=$REGISTRY docker compose up -d"
          '''
        }
      }
    }
  }
  post {
    always  { sh 'docker logout || true'; cleanWs() }
    failure { echo 'Pipeline failed' }
  }
}