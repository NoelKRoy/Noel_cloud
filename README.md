# Event-driven attendance processing on AWS and Google Cloud

One CSV represents one class. Upload it to the input bucket. The function writes a timestamped JSON summary into the output bucket. All commands below run from the extracted repository root in a single Mac Terminal session. Open report/report.html in a desktop browser to insert your real screenshots and observations and print the 7-page submission.

## 1. Prepare both accounts

Use the AWS Free plan and Google Cloud Free Trial specified in the brief. Verify plan/credit status before deploying. Enable MFA on both accounts. For AWS daily work use your IAM user. In AWS Billing → Budgets set a USD 1 alert. In Google Billing → Budgets & alerts set a ₹100 alert for this project. Alerts notify you and do not cap spending. A dedicated Google project makes final cleanup easier. No VM, cluster, database or NAT gateway is required.

Install Terraform, AWS CLI and Google Cloud CLI if needed. On macOS with Homebrew:

```sh
brew tap hashicorp/tap
brew install hashicorp/tap/terraform awscli
brew install --cask gcloud-cli
```

Open a fresh Terminal in this folder. Replace both example values below before continuing. Use the Google project ID and a lowercase register number. If either provider reports a bucket-name collision, append a short unique suffix to the register number before provisioning.

```sh
export TF_VAR_project_id="your-google-project-id"
export TF_VAR_regno="yourregno"
export AWS_DEFAULT_REGION=ap-south-1
aws configure
aws sts get-caller-identity
gcloud auth login
gcloud config set project "$TF_VAR_project_id"
gcloud auth application-default login
gcloud auth application-default set-quota-project "$TF_VAR_project_id"
gcloud services enable run.googleapis.com cloudfunctions.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com eventarc.googleapis.com pubsub.googleapis.com storage.googleapis.com iam.googleapis.com
```

## 2. Provision four private buckets

```sh
terraform -chdir=terraform init
terraform -chdir=terraform validate
terraform -chdir=terraform plan -out=attendance.tfplan
terraform -chdir=terraform apply attendance.tfplan
```

Save the plan screenshot before applying. In each storage console capture both named buckets and their Mumbai region. Check output versioning and the seven-day input expiry rule. Terraform's resource count includes the S3 configuration resources as well as the four buckets. Keep the generated state locally for cleanup and commit the generated provider lock file.

## 3. AWS Lambda

1. Select Mumbai. In CloudWatch → Log groups, create /aws/lambda/attendance-summary. Creating this group yourself allows the function to have only stream-write permissions.
2. IAM → Roles → Create role → AWS service → Lambda. Name it attendance-lambda-role. Use the Lambda service trust relationship. Skip managed policies. Under Add permissions → Create inline policy, paste aws/policy.template.json after replacing REGNO and ACCOUNT_ID. Use the 12-digit account ID from aws sts get-caller-identity. Capture the final policy.
3. Build the deployment package:

```sh
(cd aws && zip ../attendance-lambda.zip attendance.py lambda_function.py)
```

4. Lambda → Create function → Author from scratch. Name attendance-summary, Python 3.12, existing role attendance-lambda-role. Upload attendance-lambda.zip under Code. Handler: lambda_function.lambda_handler. Under Configuration → Environment variables add OUTPUT_BUCKET=attendance-out-YOURREGNO-aws using the real bucket name.
5. Add trigger → S3 → attendance-in-YOURREGNO-aws → All object create events. Keep suffix and prefix empty so the .txt test is delivered. Adding the trigger through the console also configures permission for S3 to invoke the function.

## 4. Google Cloud Run function

```sh
P="$TF_VAR_project_id"
R="$TF_VAR_regno"
RUN_SA="attendance-runtime@$P.iam.gserviceaccount.com"
EVENT_SA="attendance-trigger@$P.iam.gserviceaccount.com"
gcloud iam service-accounts create attendance-runtime
gcloud iam service-accounts create attendance-trigger
gcloud storage buckets add-iam-policy-binding "gs://attendance-in-$R-gcp" --member="serviceAccount:$RUN_SA" --role=roles/storage.objectViewer
gcloud storage buckets add-iam-policy-binding "gs://attendance-out-$R-gcp" --member="serviceAccount:$RUN_SA" --role=roles/storage.objectCreator
STORAGE_AGENT="$(gcloud storage service-agent --project="$P")"
gcloud projects add-iam-policy-binding "$P" --member="serviceAccount:$STORAGE_AGENT" --role=roles/pubsub.publisher
```

1. Cloud Run → Write a function. Name attendance-summary, region asia-south1, runtime Python 3.12. Require authentication. In runtime settings choose attendance-runtime, minimum instances 0. Set OUTPUT_BUCKET to the actual Google output bucket name.
2. Choose Add trigger → Cloud Storage. Select google.cloud.storage.object.v1.finalized, the Google input bucket, asia-south1, and attendance-trigger as the trigger service account. Accept the console's permission prompts and record each grant actually displayed. Check project-level Eventarc Event Receiver for the trigger account and Cloud Run Invoker on the destination service. If no prompt appears, inspect IAM and service permissions and grant any missing role to the trigger account. The runtime account needs only the two bucket grants.
3. In the source editor add all three files from gcp/ at the source root. Entry point: process_attendance. Deploy and wait for the function and Eventarc trigger to become ready. If a build fails with PERMISSION_DENIED, inspect the build log for the build service account mentioned, then verify that account's source-build permissions against the Google deployment documentation. Keep build permissions separate from the runtime identity.

## 5. Verify and capture evidence

```sh
python3 -m unittest discover -s tests -v
for file in samples/*; do
  aws s3 cp "$file" "s3://attendance-in-$R-aws/"
  gcloud storage cp "$file" "gs://attendance-in-$R-gcp/"
done
aws s3 ls "s3://attendance-out-$R-aws/"
gcloud storage ls "gs://attendance-out-$R-gcp/"
```

Wait for delivery and repeat the listings. Open the JSON in each output bucket: count 3, mean 78.33%, Ravi at 70%. Meera is at 75% and clears the threshold. Find CREATED and SKIPPED lines in Lambda → Monitor → CloudWatch Logs and Cloud Run → attendance-summary → Logs. Wait for the first valid summary, upload valid.csv a second time to the same input key, and confirm two different output names. The upload timestamp plus storage event sequencer/generation identifies each upload even when names repeat. The functions skip a replaced/deleted source if its original contents are unavailable.

For timing, leave both functions idle for at least 20 minutes after other tests. For AWS, upload samples/valid.csv as idle.csv and wait for its output; immediately repeat as warm.csv. Repeat the sequence independently on Google. Example upload commands:

```sh
aws s3 cp samples/valid.csv "s3://attendance-in-$R-aws/idle.csv"
# Immediately after seeing its summary:
aws s3 cp samples/valid.csv "s3://attendance-in-$R-aws/warm.csv"
gcloud storage cp samples/valid.csv "gs://attendance-in-$R-gcp/idle.csv"
# Immediately after seeing its summary:
gcloud storage cp samples/valid.csv "gs://attendance-in-$R-gcp/warm.csv"
```

Read input and output timestamps from object metadata in UTC. Subtract input time from output time; report at the precision available. The timestamp embedded in the output name is the *input event time*, so use the output object's actual metadata for the finish. Identify any initialization evidence visible in logs. Timing includes event dispatch and object I/O.

## 6. Clean up after recording results

1. Remove the S3 notification, Lambda function, its inline policy and execution role, then the precreated log group. Delete the Eventarc trigger, Google function/service and the two lab service accounts. Remove grants added solely for this lab, including residual trigger-account bindings. Preserve shared service-agent grants in shared projects. Inspect Artifact Registry and function build/source buckets for residual lab artifacts.
2. Keep test objects in the lab buckets. Run terraform -chdir=terraform destroy, review the names, then confirm. Capture the nonempty-bucket error. Some independent resources may already have been removed.
3. Edit **both** bucket definitions in terraform/main.tf, changing force_destroy from false to true. Run terraform -chdir=terraform apply, inspect its plan and confirm. Run terraform -chdir=terraform destroy again. This permanently removes the contents of these lab buckets, including stored versions.
4. Run terraform -chdir=terraform state list and inspect both consoles for remaining lab resources. Capture the two cleanup views. If the Google project was created solely for this exercise, shut it down after capturing evidence to remove residual build artifacts.

## 7. Submit

Open report/report.html. Click each evidence area to select a screenshot; click underlined observation fields to edit. Print → Save as PDF, A4, 100%, browser headers/footers off. Complete all fields before printing. Browser edits are session-local: print before closing or refreshing. The included report PDF is a draft without cloud evidence. Commit your completed PDF, provider lock file and any final Terraform changes. Push the repository to your own Git host and include its URL in the report. Keep credentials, state and plan files out of Git.

References: AWS Lambda pricing (https://aws.amazon.com/lambda/pricing/), CloudWatch logs (https://docs.aws.amazon.com/lambda/latest/dg/monitoring-cloudwatchlogs.html), Google Cloud Run pricing (https://cloud.google.com/run/pricing), Google storage event tutorial (https://cloud.google.com/run/docs/tutorials/trigger-functions-storage).
