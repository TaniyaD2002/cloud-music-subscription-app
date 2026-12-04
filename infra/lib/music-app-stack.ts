import * as path from 'path';
import { CfnOutput, Duration, RemovalPolicy, Stack, StackProps } from 'aws-cdk-lib';
import * as apigw from 'aws-cdk-lib/aws-apigateway';
import * as dynamodb from 'aws-cdk-lib/aws-dynamodb';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as logs from 'aws-cdk-lib/aws-logs';
import * as s3 from 'aws-cdk-lib/aws-s3';
import { Construct } from 'constructs';

/**
 * Serverless backend for the music subscription app:
 * three DynamoDB tables, a private S3 bucket for album art,
 * a Python Lambda and a REST API in front of it.
 *
 * Everything the assignment scripts (01-05) created by hand is defined here as code.
 */
export class MusicAppStack extends Stack {
  constructor(scope: Construct, id: string, props?: StackProps) {
    super(scope, id, props);

    // Demo project: tear everything down with `cdk destroy`.
    const removalPolicy = RemovalPolicy.DESTROY;

    const loginTable = new dynamodb.TableV2(this, 'LoginTable', {
      partitionKey: { name: 'email', type: dynamodb.AttributeType.STRING },
      removalPolicy,
    });

    const musicTable = new dynamodb.TableV2(this, 'MusicTable', {
      partitionKey: { name: 'title', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'artist_album', type: dynamodb.AttributeType.STRING },
      globalSecondaryIndexes: [
        {
          indexName: 'artist-year-index',
          partitionKey: { name: 'artist', type: dynamodb.AttributeType.STRING },
          sortKey: { name: 'year', type: dynamodb.AttributeType.STRING },
        },
      ],
      localSecondaryIndexes: [
        {
          indexName: 'title-year-index',
          sortKey: { name: 'year', type: dynamodb.AttributeType.STRING },
        },
      ],
      removalPolicy,
    });

    const subscriptionsTable = new dynamodb.TableV2(this, 'SubscriptionsTable', {
      partitionKey: { name: 'email', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'title_artist_album', type: dynamodb.AttributeType.STRING },
      removalPolicy,
    });

    const imagesBucket = new s3.Bucket(this, 'ImagesBucket', {
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      encryption: s3.BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      removalPolicy,
      autoDeleteObjects: true,
    });

    const apiLogGroup = new logs.LogGroup(this, 'ApiFunctionLogs', {
      retention: logs.RetentionDays.TWO_WEEKS,
      removalPolicy,
    });

    const apiFunction = new lambda.Function(this, 'ApiFunction', {
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'handler.lambda_handler',
      code: lambda.Code.fromAsset(path.join(__dirname, '..', '..', 'lambda'), {
        exclude: ['*.zip', '__pycache__'],
      }),
      memorySize: 256,
      timeout: Duration.seconds(10),
      logGroup: apiLogGroup,
      environment: {
        LOGIN_TABLE: loginTable.tableName,
        MUSIC_TABLE: musicTable.tableName,
        SUBSCRIPTIONS_TABLE: subscriptionsTable.tableName,
        S3_BUCKET: imagesBucket.bucketName,
      },
    });

    // Least-privilege access: only what each route needs.
    loginTable.grantReadWriteData(apiFunction);
    musicTable.grantReadData(apiFunction);
    subscriptionsTable.grantReadWriteData(apiFunction);
    imagesBucket.grantRead(apiFunction); // needed to sign presigned GET URLs

    const api = new apigw.RestApi(this, 'MusicApi', {
      restApiName: 'music-subscription-api',
      deployOptions: { stageName: 'prod', throttlingRateLimit: 20, throttlingBurstLimit: 40 },
      defaultCorsPreflightOptions: {
        allowOrigins: apigw.Cors.ALL_ORIGINS,
        allowMethods: ['GET', 'POST', 'DELETE', 'OPTIONS'],
        allowHeaders: ['Content-Type'],
      },
    });

    const integration = new apigw.LambdaIntegration(apiFunction);
    api.root.addResource('login').addMethod('POST', integration);
    api.root.addResource('register').addMethod('POST', integration);
    api.root.addResource('logout').addMethod('POST', integration);
    api.root.addResource('music').addResource('query').addMethod('GET', integration);
    const subs = api.root.addResource('subscriptions');
    for (const method of ['GET', 'POST', 'DELETE']) {
      subs.addMethod(method, integration);
    }

    new CfnOutput(this, 'ApiUrl', { value: api.url });
    new CfnOutput(this, 'ImagesBucketName', { value: imagesBucket.bucketName });
    new CfnOutput(this, 'MusicTableName', { value: musicTable.tableName });
  }
}
