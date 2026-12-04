#!/usr/bin/env node
import { App, Tags } from 'aws-cdk-lib';
import { MusicAppStack } from '../lib/music-app-stack';

const app = new App();

const stack = new MusicAppStack(app, 'MusicAppStack', {
  env: {
    account: process.env.CDK_DEFAULT_ACCOUNT,
    region: process.env.CDK_DEFAULT_REGION ?? 'us-east-1',
  },
  description: 'Cloud music subscription app - serverless backend (DynamoDB, S3, Lambda, API Gateway)',
});

Tags.of(stack).add('project', 'cloud-music-subscription-app');
