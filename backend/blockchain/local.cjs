const ganache = require('ganache');
const wallet = process.env.FARMCHAIN_LOCAL_TEST_KEY ? {accounts:[{secretKey:process.env.FARMCHAIN_LOCAL_TEST_KEY,balance:'0x3635C9ADC5DEA00000'}]} : {deterministic:true};
const server = ganache.server({chain:{chainId:31337},wallet,logging:{quiet:true}});
server.listen(Number(process.env.FARMCHAIN_LOCAL_CHAIN_PORT || 8545),'127.0.0.1').then(()=>console.log('Local EVM ready'));
process.on('SIGTERM',()=>server.close());
