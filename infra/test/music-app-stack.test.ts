import { App } from 'aws-cdk-lib';
import { Match, Template } from 'aws-cdk-lib/assertions';
import { MusicAppStack } from '../lib/music-app-stack';

const template = Template.fromStack(new MusicAppStack(new App(), 'TestStack'));

test('creates the three DynamoDB tables', () => {
  template.resourceCountIs('AWS::DynamoDB::GlobalTable', 3);
});

test('music table has the artist-year GSI', () => {
  template.hasResourceProperties('AWS::DynamoDB::GlobalTable', {
    GlobalSecondaryIndexes: Match.arrayWith([
      Match.objectLike({ IndexName: 'artist-year-index' }),
    ]),
  });
});

test('images bucket is private and encrypted', () => {
  template.hasResourceProperties('AWS::S3::Bucket', {
    PublicAccessBlockConfiguration: {
      BlockPublicAcls: true,
      BlockPublicPolicy: true,
      IgnorePublicAcls: true,
      RestrictPublicBuckets: true,
    },
    BucketEncryption: Match.anyValue(),
  });
});

test('lambda runs Python 3.12 and gets table names from the environment', () => {
  template.hasResourceProperties('AWS::Lambda::Function', {
    Runtime: 'python3.12',
    Handler: 'handler.lambda_handler',
    Environment: {
      Variables: Match.objectLike({
        LOGIN_TABLE: Match.anyValue(),
        MUSIC_TABLE: Match.anyValue(),
        SUBSCRIPTIONS_TABLE: Match.anyValue(),
        S3_BUCKET: Match.anyValue(),
      }),
    },
  });
});

test('API exposes every route the frontend calls', () => {
  for (const part of ['login', 'register', 'logout', 'query', 'subscriptions']) {
    template.hasResourceProperties('AWS::ApiGateway::Resource', { PathPart: part });
  }
});

test('lambda has no wildcard IAM permissions', () => {
  const policies = template.findResources('AWS::IAM::Policy');
  for (const policy of Object.values(policies)) {
    for (const statement of (policy as any).Properties.PolicyDocument.Statement) {
      expect(statement.Action).not.toEqual('*');
      expect(statement.Resource).not.toEqual('*');
    }
  }
});
