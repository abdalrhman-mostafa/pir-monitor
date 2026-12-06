pipeline {
  agent any
  parameters {
    string(name: 'AWS_ACCOUNT_ID', defaultValue: '341147942717',
      description: '12-digit AWS account ID containing the pir-exporter ECR repository')
    string(name: 'SERVER_IP', defaultValue: '51.20.113.65',
      description: 'EC2 Elastic IP from terraform output server_ip; required for main deploys')
  }
  environment {
    AWS_REGION = 'eu-north-1'
    TAG = "${env.BUILD_NUMBER}-${env.GIT_COMMIT?.take(7) ?: 'local'}"
  }
  stages {
    stage('Lint & Test') {
      steps {
        dir('exporter') {
          sh '''
            docker run --rm \
              -e PYTHONDONTWRITEBYTECODE=1 \
              -v "$WORKSPACE/exporter:/work" -w /work \
              python:3.12-slim sh -c '
                pip install --disable-pip-version-check -r requirements.txt flake8 pytest &&
                flake8 app.py test_app.py --max-line-length=100 &&
                pytest -q -p no:cacheprovider
              '
          '''
        }
      }
    }
    stage('Build') {
      steps {
        script {
          if (!(params.AWS_ACCOUNT_ID ==~ /[0-9]{12}/)) {
            error('AWS_ACCOUNT_ID must be the 12-digit account ID from Terraform output ecr_registry')
          }
          env.REGISTRY = "${params.AWS_ACCOUNT_ID}.dkr.ecr.${env.AWS_REGION}.amazonaws.com"
          env.IMAGE = "${env.REGISTRY}/pir-exporter"
        }
        sh 'docker build --pull -t "$IMAGE:$TAG" -t "$IMAGE:latest" exporter/'
      }
    }
    // stage('Trivy Scan') {
    //   steps {
    //     sh 'trivy image --exit-code 1 --severity HIGH,CRITICAL "$IMAGE:$TAG"'
    //   }
    // }
    stage('Push to ECR') {
      when { branch 'main' }
      steps {
        withCredentials([[$class: 'AmazonWebServicesCredentialsBinding',
                          credentialsId: 'aws-cred-eks-id']]) {
          sh '''
            set -eu
            aws ecr get-login-password --region "$AWS_REGION" |
              docker login --username AWS --password-stdin "$REGISTRY"
            docker push "$IMAGE:$TAG"
            docker push "$IMAGE:latest"
          '''
        }
      }
    }
    stage('Deploy via SSH') {
      when { branch 'main' }
      steps {
        script {
          def octets = params.SERVER_IP.tokenize('.')
          if (octets.size() != 4 ||
              !octets.every { it ==~ /[0-9]{1,3}/ && it.toInteger() <= 255 }) {
            error('Set SERVER_IP to the EC2 Elastic IP from terraform output server_ip')
          }
        }
        sshagent(['server-ssh']) {
          sh '''
            set -eu
            scp -o StrictHostKeyChecking=accept-new \
              deploy/docker-compose.yml deploy/mosquitto.conf \
              deploy/prometheus.yml deploy/prometheus-alerts.yml \
              "ubuntu@$SERVER_IP:/opt/pir/"
            scp -o StrictHostKeyChecking=accept-new -r deploy/grafana \
              "ubuntu@$SERVER_IP:/opt/pir/"
            ssh -o StrictHostKeyChecking=accept-new "ubuntu@$SERVER_IP" "
              set -eu
              cd /opt/pir
              aws ecr get-login-password --region '$AWS_REGION' |
                docker login --username AWS --password-stdin '$REGISTRY'
              export REGISTRY='$REGISTRY' TAG='$TAG'
              docker compose --env-file .env -f docker-compose.yml pull
              docker compose --env-file .env -f docker-compose.yml up -d --remove-orphans
            "
          '''
        }
      }
    }
  }
  post {
    always {
      script {
        if (env.REGISTRY) {
          sh 'docker logout "$REGISTRY" || true'
        }
      }
      cleanWs()
    }
  }
}
